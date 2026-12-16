"""Chat provider registry: expose only providers that have an API key and models configured."""
from app.config import settings
from app.providers.llm.base import LLMProvider
from app.services import usage
from app.providers.llm.claude_llm import ClaudeLLM
from app.providers.llm.gemini_llm import GeminiLLM
from app.providers.llm.openai_llm import OpenAILLM


class ProviderUnavailable(ValueError):
    """The requested provider/model is unknown or not configured."""


_PROVIDERS: dict[str, LLMProvider] = {p.name: p for p in (GeminiLLM(), ClaudeLLM(), OpenAILLM())}


def available_providers() -> list[dict]:
    """[{name, label, models}] for every configured provider (used by GET /chat/models)."""
    return [
        {"name": p.name, "label": p.label, "models": p.models()}
        for p in _PROVIDERS.values()
        if p.is_configured()
    ]


def default_selection() -> tuple[str, str] | None:
    """The provider/model used when the client does not choose one."""
    available = {p["name"]: p for p in available_providers()}
    if not available:
        return None
    name = settings.default_llm_provider if settings.default_llm_provider in available else next(iter(available))
    return name, available[name]["models"][0]


def resolve(provider: str | None, model: str | None) -> tuple[str, str]:
    """Validate a provider/model choice, filling in defaults. Raises ProviderUnavailable."""
    if not provider and not model:
        default = default_selection()
        if default is None:
            raise ProviderUnavailable(
                "No AI provider is configured. Set at least one API key in .env "
                "(GEMINI_API_KEY, ANTHROPIC_API_KEY or OPENAI_API_KEY)."
            )
        return default
    if not provider:
        raise ProviderUnavailable("A provider is required when a model is specified.")
    p = _PROVIDERS.get(provider)
    if p is None or not p.is_configured():
        raise ProviderUnavailable(f"Provider '{provider}' is not available.")
    chosen = model or p.models()[0]
    if chosen not in p.models():
        raise ProviderUnavailable(f"Model '{chosen}' is not available for provider '{provider}'.")
    return provider, chosen


def generate(
    system_prompt: str,
    user_prompt: str,
    provider: str | None = None,
    model: str | None = None,
    temperature: float = 0.2,
    max_output_tokens: int | None = None,
) -> str:
    name, chosen = resolve(provider, model)
    usage.begin_llm_usage()
    text = _PROVIDERS[name].generate(
        chosen,
        system_prompt,
        user_prompt,
        temperature,
        max_output_tokens or settings.generation_max_output_tokens,
    )
    # Recorded only after success (spec 003, FR-004). Estimated when the SDK reported no counts.
    reported = usage.take_llm_usage()
    if reported is None:
        input_tokens, output_tokens, estimated = usage.estimate_tokens(system_prompt + user_prompt), usage.estimate_tokens(text), True
    else:
        (input_tokens, output_tokens), estimated = reported, False
    usage.record(name, chosen, input_tokens, output_tokens, estimated, default_kind="chat")
    return text
