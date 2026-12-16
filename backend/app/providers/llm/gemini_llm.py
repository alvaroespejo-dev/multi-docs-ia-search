"""Gemini chat provider (google-genai SDK) with fallback across configured Gemini models."""
import logging

from google import genai
from google.genai import types

from app.config import settings
from app.providers.errors import ProviderNotConfigured
from app.providers.llm.base import LLMProvider
from app.services.usage import report_llm_usage
from app.providers.retry import RETRYABLE_CODES, call_with_retries, status_code_of

log = logging.getLogger(__name__)

_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if not settings.gemini_api_key:
        raise ProviderNotConfigured("GEMINI_API_KEY is not set in .env")
    if _client is None:
        _client = genai.Client(api_key=settings.gemini_api_key)
    return _client


class GeminiLLM(LLMProvider):
    name = "gemini"
    label = "Gemini"

    def is_configured(self) -> bool:
        return bool(settings.gemini_api_key and self.models())

    def models(self) -> list[str]:
        return settings.models_for(self.name)

    def generate(self, model, system_prompt, user_prompt, temperature, max_output_tokens) -> str:
        client = _get_client()
        # Try the chosen model first, then the other configured Gemini models.
        candidates = [model] + [m for m in self.models() if m != model]
        last_error: Exception | None = None
        for candidate in candidates:

            def _call(m=candidate) -> str:
                response = client.models.generate_content(
                    model=m,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=temperature,
                        max_output_tokens=max_output_tokens,
                    ),
                )
                if not response.text:
                    raise RuntimeError("Gemini returned an empty response")
                meta = response.usage_metadata
                report_llm_usage(getattr(meta, "prompt_token_count", None), getattr(meta, "candidates_token_count", None))
                return response.text

            try:
                return call_with_retries(_call, label=f"Gemini generate ({candidate})")
            except Exception as exc:
                last_error = exc
                code = status_code_of(exc)
                if code == 404 or code in RETRYABLE_CODES:
                    log.warning("Gemini model %s failed (%s), trying next", candidate, exc)
                    continue
                raise
        assert last_error is not None
        raise last_error
