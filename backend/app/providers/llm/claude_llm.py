"""Claude chat provider (anthropic SDK)."""
import logging

import anthropic

from app.config import settings
from app.providers.errors import ProviderNotConfigured
from app.providers.llm.base import LLMProvider
from app.services.usage import report_llm_usage
from app.providers.retry import call_with_retries

log = logging.getLogger(__name__)

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if not settings.anthropic_api_key:
        raise ProviderNotConfigured("ANTHROPIC_API_KEY is not set in .env")
    if _client is None:
        # The SDK has its own retries; ours add backoff on top for longer outages.
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key, max_retries=1)
    return _client


class ClaudeLLM(LLMProvider):
    name = "claude"
    label = "Claude"

    def is_configured(self) -> bool:
        return bool(settings.anthropic_api_key and self.models())

    def models(self) -> list[str]:
        return settings.models_for(self.name)

    def generate(self, model, system_prompt, user_prompt, temperature, max_output_tokens) -> str:
        client = _get_client()

        def _call() -> str:
            # Current Claude models reject non-default sampling parameters, so
            # `temperature` is intentionally not sent. Adaptive thinking shares the
            # token budget with the answer, hence the generous max_tokens floor.
            response = client.messages.create(
                model=model,
                max_tokens=max(max_output_tokens, 8000),
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
                thinking={"type": "adaptive"},
                output_config={"effort": settings.claude_effort},
            )
            if response.stop_reason == "refusal":
                raise RuntimeError("Claude declined to answer this request")
            text = "".join(b.text for b in response.content if b.type == "text").strip()
            if not text:
                raise RuntimeError("Claude returned an empty response")
            usage = getattr(response, "usage", None)
            report_llm_usage(getattr(usage, "input_tokens", None), getattr(usage, "output_tokens", None))
            return text

        return call_with_retries(_call, max_attempts=3, label=f"Claude generate ({model})")
