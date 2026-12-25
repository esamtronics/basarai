import io
from itertools import pairwise

import pytest
from PIL import Image, ImageChops
from pydantic import ValidationError

from app.models.generation import GenerateRequest, TextFontEnum
from app.services import text_overlay
from app.services.presets import PLATFORM_PRESETS
from app.services.prompt_composer import build_platform_context, compose_full_prompt
from app.services.providers.base import ProviderError
from app.services.text_overlay import _fit, _load_font, apply_text_overlay

ALL_STYLES = [
    pytest.param(
        style,
        marks=pytest.mark.skipif(
            not text_overlay.text_overlay_available(style),
            reason="Amiri is only installed in the Docker image",
        ),
        id=style.value,
    )
    for style in TextFontEnum
]
LONG_TEXT = ("مخبز النور يقدّم لكم صباحًا كل المخبوزات " * 5)[:120].strip()


def _png(width: int, height: int) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), (200, 170, 120)).save(out, format="PNG")
    return out.getvalue()


def _changed_box(before: bytes, after: bytes) -> tuple[int, int, int, int]:
    a = Image.open(io.BytesIO(before)).convert("RGB")
    b = Image.open(io.BytesIO(after)).convert("RGB")
    assert a.size == b.size
    box = ImageChops.difference(a, b).getbbox()
    assert box is not None
    return box


def test_bundled_fonts_are_present():
    for style in set(TextFontEnum) - {TextFontEnum.naskh}:
        assert text_overlay.text_overlay_available(style), style


@pytest.mark.parametrize("style", ALL_STYLES)
def test_arabic_letters_are_joined(style):
    font = _load_font(style, 60)
    joined = bytes(font.getmask("مخبز"))
    separate = bytes(font.getmask("\u200c".join("مخبز")))
    assert joined != separate


@pytest.mark.parametrize("style", ALL_STYLES)
def test_font_has_every_character_we_need(style):
    font = _load_font(style, 60)
    missing = font.getmask("\U0010fffe")
    text = "ابتثجحخدذرزسشصضطظعغفقكلمنهويءآأإؤئةى٠١٢٣٤٥٦٧٨٩،؟!%0123456789ABCabc"
    if style is not TextFontEnum.kufi:
        text += "٪"
    for char in text:
        mask = font.getmask(char)
        assert (mask.size, bytes(mask)) != (missing.size, bytes(missing)), char


def test_kufi_swaps_the_percent_sign_it_does_not_have():
    image = _png(1080, 1080)
    arabic = apply_text_overlay(image, "خصم ٢٠٪", TextFontEnum.kufi)
    assert arabic == apply_text_overlay(image, "خصم ٢٠%", TextFontEnum.kufi)


@pytest.mark.parametrize("style", ALL_STYLES)
def test_lines_never_touch(style):
    font, lines, baselines, _ = _fit(LONG_TEXT, style, 1080, 1080)
    assert len(lines) > 1
    boxes = [font.getbbox(line, anchor="ls") for line in lines]
    for (upper, upper_base), (lower, lower_base) in pairwise(zip(boxes, baselines)):
        assert upper_base + upper[3] < lower_base + lower[1]


@pytest.mark.parametrize("style", ALL_STYLES)
def test_text_goes_at_the_bottom_or_the_top(style):
    before = _png(1080, 1080)
    text = "خصم ٢٠٪ بمناسبة الافتتاح"
    assert _changed_box(before, apply_text_overlay(before, text, style))[1] > 540
    after = apply_text_overlay(before, text, style, at_top=True)
    assert _changed_box(before, after)[3] < 540


@pytest.mark.parametrize("style", ALL_STYLES)
def test_longest_text_fits_every_preset(style):
    for width, height, name in PLATFORM_PRESETS.values():
        font, lines, _, block_height = _fit(LONG_TEXT, style, width, height)
        assert " ".join(lines) == LONG_TEXT, name
        assert max(font.getlength(line) for line in lines) <= width * 0.84, name
        assert block_height <= height * 0.40, name


def test_missing_font_gives_a_clear_error(monkeypatch):
    monkeypatch.setitem(text_overlay.FONT_PATHS, TextFontEnum.ruqaa, "/missing.ttf")
    with pytest.raises(ProviderError) as exc:
        apply_text_overlay(_png(100, 100), "نص")
    assert exc.value.code == "TEXT_RENDER_FAILED"


def _request(**extra) -> GenerateRequest:
    return GenerateRequest(
        prompt="a bakery", provider="openai", platform_preset="instagram_post", **extra
    )


def test_font_defaults_to_ruqaa_and_rejects_unknown_names():
    assert _request().text_font is TextFontEnum.ruqaa
    assert _request(text_font="kufi").text_font is TextFontEnum.kufi
    with pytest.raises(ValidationError):
        _request(text_font="comic")


def test_image_text_is_optional_and_trimmed():
    assert _request().image_text is None
    assert _request(image_text="   ").image_text is None
    assert _request(image_text="  خصم   اليوم ").image_text == "خصم اليوم"


def test_image_text_is_limited_to_120_characters():
    with pytest.raises(ValidationError):
        _request(image_text="م" * 121)


def _prompt(**extra) -> str:
    return compose_full_prompt(
        user_prompt="a bakery",
        brand_context=None,
        platform=build_platform_context("instagram_post", 1080, 1080, "1:1"),
        logo_mode="none",
        brand_has_logo=False,
        **extra,
    )


def test_prompt_asks_for_no_text_only_when_basar_adds_it():
    assert "=== NO TEXT ===" not in _prompt()
    prompt = _prompt(text_added_later=True)
    assert prompt.index("=== NO TEXT ===") < prompt.index("=== IMAGE REQUEST ===")
