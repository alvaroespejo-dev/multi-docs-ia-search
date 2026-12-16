"""Answer-generation facade. The provider and model are chosen per request (see app/providers/llm)."""
from app.providers.llm import generate as _generate


def generate(
    system_prompt: str,
    user_prompt: str,
    provider: str | None = None,
    model: str | None = None,
    temperature: float = 0.2,
    max_output_tokens: int | None = None,
) -> str:
    """Generate text with the selected provider/model (defaults to the first configured one)."""
    return _generate(
        system_prompt,
        user_prompt,
        provider=provider,
        model=model,
        temperature=temperature,
        max_output_tokens=max_output_tokens,
    )
