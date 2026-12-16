"""ChatGPT / OpenAI chat provider (openai SDK, Chat Completions)."""
import logging

from openai import OpenAI

from app.config import settings
from app.providers.errors import ProviderNotConfigured
from app.providers.llm.base import LLMProvider
from app.services.usage import report_llm_usage
from app.providers.retry import call_with_retries

log = logging.getLogger(__name__)

_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    if not settings.openai_api_key:
        raise ProviderNotConfigured("OPENAI_API_KEY is not set in .env")
    if _client is None:
        _client = OpenAI(api_key=settings.openai_api_key, max_retries=1)
    return _client


class OpenAILLM(LLMProvider):
    name = "openai"
    label = "ChatGPT"

    def is_configured(self) -> bool:
        return bool(settings.openai_api_key and self.models())

    def models(self) -> list[str]:
        return settings.models_for(self.name)

    def generate(self, model, system_prompt, user_prompt, temperature, max_output_tokens) -> str:
        client = _get_client()

        def _call() -> str:
            # `temperature` is not sent: several current OpenAI models only accept the default.
            response = client.chat.completions.create(
                model=model,
                max_completion_tokens=max(max_output_tokens, 4000),
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            )
            text = (response.choices[0].message.content or "").strip()
            if not text:
                raise RuntimeError("OpenAI returned an empty response")
            usage = getattr(response, "usage", None)
            report_llm_usage(getattr(usage, "prompt_tokens", None), getattr(usage, "completion_tokens", None))
            return text

        return call_with_retries(_call, max_attempts=3, label=f"OpenAI generate ({model})")
