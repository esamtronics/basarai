import base64
import logging

import httpx

from app.services.providers.base import ProviderError, ProviderResult

logger = logging.getLogger(__name__)

CLOUDFLARE_MODEL = "@cf/black-forest-labs/flux-1-schnell"
MAX_PROMPT_CHARS = 2048


async def cloudflare_generate(
    *,
    account_id: str,
    api_token: str,
    prompt: str,
) -> ProviderResult:
    logger.info("cloudflare_generate: model=%s", CLOUDFLARE_MODEL)
    async with httpx.AsyncClient(timeout=httpx.Timeout(120.0)) as client:
        response = await client.post(
            f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{CLOUDFLARE_MODEL}",
            headers={"Authorization": f"Bearer {api_token}"},
            # The user's request comes last in the composed prompt, so an
            # over-long prompt is trimmed from the front.
            json={"prompt": prompt[-MAX_PROMPT_CHARS:]},
        )
    if response.status_code >= 400:
        logger.error(
            "cloudflare_generate http error: status=%s body=%s",
            response.status_code,
            response.text[:1000],
        )
    response.raise_for_status()

    try:
        image_bytes = base64.b64decode(response.json()["result"]["image"])
    except (KeyError, TypeError, ValueError) as e:
        raise ProviderError(
            "EMPTY_RESPONSE",
            "The provider returned no image. Please try again.",
        ) from e

    return ProviderResult(
        image_bytes=image_bytes,
        request_id=response.headers.get("cf-ray"),
    )
