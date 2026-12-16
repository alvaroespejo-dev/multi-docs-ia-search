import logging
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

log = logging.getLogger(__name__)

# Output dimension for embeddings. The pgvector column is created with this size,
# so changing it (or the provider/model) requires re-indexing every document.
SUPPORTED_EMBEDDING_PROVIDERS = ("gemini", "openai", "voyage")
SUPPORTED_LLM_PROVIDERS = ("gemini", "claude", "openai")


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"  # "development", "production", "test"

    database_url: str = "postgresql+psycopg://raguser:ragpass@localhost:5432/ragdb"
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    cors_origins: str = (
        "http://localhost:5173,"
        "http://127.0.0.1:5173,"
        "http://localhost:3000,"
        "http://127.0.0.1:3000,"
        "http://localhost,"
        "http://localhost:80"
    )

    # --- Provider API keys (a provider is offered in the UI only if its key is set) ---
    gemini_api_key: str = ""
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    voyage_api_key: str = ""

    # --- Chat models offered per provider (comma-separated; first is the default) ---
    gemini_models: str = "gemini-3.5-flash-lite,gemini-3.5-flash"
    claude_models: str = "claude-opus-5-5,claude-sonnet-5-5,claude-haiku-5-5"
    openai_models: str = ""  # set e.g. OPENAI_MODELS=<model id>; no default is assumed

    default_llm_provider: str = "gemini"
    claude_effort: str = "high"  # low | medium | high | xhigh | max
    generation_max_output_tokens: int = 2048

    # --- Embeddings (fixed per installation; changing them requires re-indexing) ---
    embedding_provider: str = "gemini"
    embedding_model: str = "gemini-embedding-001"
    embedding_dim: int = 768
    embedding_batch_size: int = 32

    # USD per 1M tokens, JSON: {"provider:model": {"input": n, "output": n}} (spec 003)
    model_prices: str = ""

    upload_dir: str = "uploads"
    max_upload_mb: int = 20
    max_files_per_upload: int = 10
    chunk_size: int = 1000
    chunk_overlap: int = 200

    # Retrieval
    retrieval_top_k: int = 5
    retrieval_score_threshold: float = 0.25
    max_context_chars: int = 8000

    # RAG graph
    rag_max_retrieval_attempts: int = 2  # 1 = no retry; 2 = one reformulated retry

    # Chat
    max_history_messages: int = 10

    @property
    def allowed_origins(self) -> list[str]:
        return _split(self.cors_origins)

    @property
    def embedding_signature(self) -> str:
        """Identifies the embedding space; stored per document to detect stale indexes."""
        return f"{self.embedding_provider}:{self.embedding_model}:{self.embedding_dim}"

    def models_for(self, provider: str) -> list[str]:
        return _split({
            "gemini": self.gemini_models,
            "claude": self.claude_models,
            "openai": self.openai_models,
        }.get(provider, ""))

    def api_key_for(self, provider: str) -> str:
        return {
            "gemini": self.gemini_api_key,
            "claude": self.anthropic_api_key,
            "openai": self.openai_api_key,
            "voyage": self.voyage_api_key,
        }.get(provider, "")

    @model_validator(mode="after")
    def validate_settings(self):
        if self.embedding_provider not in SUPPORTED_EMBEDDING_PROVIDERS:
            raise ValueError(
                f"EMBEDDING_PROVIDER must be one of {SUPPORTED_EMBEDDING_PROVIDERS}, "
                f"got '{self.embedding_provider}'"
            )
        if self.environment == "production":
            if self.jwt_secret in ("change-me", "", "secret") or len(self.jwt_secret) < 32:
                raise ValueError(
                    "In production (ENVIRONMENT=production), JWT_SECRET must be configured with "
                    "a secure random secret of at least 32 characters."
                )
        elif self.jwt_secret == "change-me":
            log.warning(
                "Insecure default JWT_SECRET is currently in use. Set JWT_SECRET in .env for production."
            )
        return self


settings = Settings()
