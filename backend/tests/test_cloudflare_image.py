import asyncio
import base64
import json

import httpx
import pytest

from app.services.providers import cloudflare_image
from app.services.providers.base import ProviderError


def _generate(monkeypatch, response: httpx.Response, prompt: str = "a bakery"):
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return response

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        cloudflare_image.httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    result = asyncio.run(
        cloudflare_image.cloudflare_generate(
            account_id="acc", api_token="tok", prompt=prompt
        )
    )
    return result, requests[0]


def test_returns_decoded_image(monkeypatch):
    body = {"result": {"image": base64.b64encode(b"jpeg").decode()}, "success": True}
    result, request = _generate(monkeypatch, httpx.Response(200, json=body))

    assert result.image_bytes == b"jpeg"
    assert request.headers["authorization"] == "Bearer tok"
    assert request.url.path == (
        "/client/v4/accounts/acc/ai/run/@cf/black-forest-labs/flux-1-schnell"
    )


def test_long_prompt_keeps_the_user_request(monkeypatch):
    body = {"result": {"image": base64.b64encode(b"jpeg").decode()}}
    _, request = _generate(
        monkeypatch, httpx.Response(200, json=body), prompt="x" * 3000 + "20% discount"
    )

    sent = json.loads(request.content)["prompt"]
    assert len(sent) == 2048
    assert sent.endswith("20% discount")


def test_missing_image_raises_empty_response(monkeypatch):
    with pytest.raises(ProviderError) as exc:
        _generate(monkeypatch, httpx.Response(200, json={"result": None}))
    assert exc.value.code == "EMPTY_RESPONSE"


def test_http_error_is_raised(monkeypatch):
    with pytest.raises(httpx.HTTPStatusError):
        _generate(monkeypatch, httpx.Response(429, json={"errors": []}))
