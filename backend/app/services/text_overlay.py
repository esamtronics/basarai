import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, features

from app.models.generation import TextFontEnum
from app.services.providers.base import ProviderError

# Bundled fonts come from github.com/google/fonts (OFL, licences alongside).
_BUNDLED = Path(__file__).resolve().parent.parent / "assets" / "fonts"
FONT_PATHS: dict[TextFontEnum, str] = {
    TextFontEnum.ruqaa: str(_BUNDLED / "ArefRuqaa-Bold.ttf"),
    TextFontEnum.rakkas: str(_BUNDLED / "Rakkas-Regular.ttf"),
    TextFontEnum.lalezar: str(_BUNDLED / "Lalezar-Regular.ttf"),
    TextFontEnum.tajawal: str(_BUNDLED / "Tajawal-Bold.ttf"),
    TextFontEnum.kufi: str(_BUNDLED / "ReemKufi-Variable.ttf"),
    # Installed by the Dockerfile (fonts-hosny-amiri).
    TextFontEnum.naskh: "/usr/share/fonts/opentype/fonts-hosny-amiri/Amiri-Bold.ttf",
}

MAX_WIDTH_RATIO = 0.84
MAX_HEIGHT_RATIO = 0.40
MAX_FONT_RATIO = 0.11
MIN_FONT_PX = 12
MIN_LINE_SPACING = 1.25
LINE_GAP = 0.15


def _load_font(style: TextFontEnum, size: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(
        FONT_PATHS[style], size, layout_engine=ImageFont.Layout.RAQM
    )
    if style is TextFontEnum.kufi:
        font.set_variation_by_axes([700])
    return font


def text_overlay_available(style: TextFontEnum) -> bool:
    # Without raqm, Arabic letters come out disconnected and in reverse order.
    if not features.check("raqm"):
        return False
    try:
        _load_font(style, MIN_FONT_PX)
    except OSError:
        return False
    return True


def _wrap(text: str, font: ImageFont.FreeTypeFont, max_width: float) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and font.getlength(candidate) > max_width:
            lines.append(current)
            current = word
        else:
            current = candidate
    return [*lines, current]


def _baselines(lines: list[str], font: ImageFont.FreeTypeFont) -> tuple[list[int], int]:
    """Baseline of each line and the block height, measured from the real letters.

    Fonts differ a lot in how far letters and diacritics reach, so fixed line
    spacing would let marks touch the line above.
    """
    boxes = [font.getbbox(line, anchor="ls") for line in lines]
    spacing = max(
        [font.size * MIN_LINE_SPACING]
        + [
            above[3] - below[1] + font.size * LINE_GAP
            for above, below in zip(boxes, boxes[1:])
        ]
    )
    first = -boxes[0][1]
    baselines = [round(first + i * spacing) for i in range(len(lines))]
    return baselines, round(baselines[-1] + boxes[-1][3])


def _fit(
    text: str, style: TextFontEnum, width: int, height: int
) -> tuple[ImageFont.FreeTypeFont, list[str], list[int], int]:
    max_width = width * MAX_WIDTH_RATIO
    size = max(MIN_FONT_PX, round(min(width, height) * MAX_FONT_RATIO))
    while True:
        font = _load_font(style, size)
        lines = _wrap(text, font, max_width)
        baselines, block_height = _baselines(lines, font)
        fits = (
            block_height <= height * MAX_HEIGHT_RATIO
            and max(font.getlength(line) for line in lines) <= max_width
        )
        if fits or size == MIN_FONT_PX:
            return font, lines, baselines, block_height
        size = max(MIN_FONT_PX, size - 2)


def apply_text_overlay(
    image_bytes: bytes,
    text: str,
    style: TextFontEnum = TextFontEnum.ruqaa,
    *,
    at_top: bool = False,
) -> bytes:
    if not text_overlay_available(style):
        raise ProviderError(
            "TEXT_RENDER_FAILED",
            "Basar could not write the text on the image. Rebuild the app with `make restart`.",
        )
    if style is TextFontEnum.kufi:
        text = text.replace("٪", "%")  # Reem Kufi has no Arabic percent sign.

    base = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
    width, height = base.size
    font, lines, baselines, block_height = _fit(text, style, width, height)

    # Vertical formats keep clear of the app buttons at the top and bottom.
    margin = round(height * (0.18 if height > width else 0.06))
    top = margin if at_top else height - margin - block_height

    text_mask = Image.new("L", base.size, 0)
    draw = ImageDraw.Draw(text_mask)
    for line, baseline in zip(lines, baselines):
        draw.text((width / 2, top + baseline), line, font=font, fill=255, anchor="ms")

    # Soft dark glow around the letters keeps them readable on any picture.
    glow = text_mask.filter(ImageFilter.MaxFilter(5)).filter(
        ImageFilter.GaussianBlur(font.size * 0.16)
    )
    glow = glow.point(lambda v: min(200, v * 3))
    base.paste((0, 0, 0, 255), mask=glow)
    base.paste((255, 255, 255, 255), mask=text_mask)

    out = io.BytesIO()
    base.convert("RGB").save(out, format="PNG")
    return out.getvalue()
