from datetime import date, datetime
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    computed_field,
    field_validator,
)

from app.config import settings
from app.models import DocStatus, Role
from app.security import MAX_PASSWORD_BYTES


class RegisterIn(BaseModel):
    email: EmailStr
    password: str

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        if len(v) < 8:
            raise ValueError("Password must be at least 8 characters")
        if len(v.encode("utf-8")) > MAX_PASSWORD_BYTES:
            raise ValueError("Password must be at most 72 bytes")
        return v


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    role: Role
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class RoleUpdate(BaseModel):
    role: Role


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    size_bytes: int
    page_count: int
    status: DocStatus
    error: str | None
    uploaded_by: int
    embedding_model: str | None = None
    created_at: datetime

    @computed_field
    @property
    def needs_reindex(self) -> bool:
        """True when the document was indexed with a different embedding provider/model/dimension."""
        return self.status == DocStatus.indexed and self.embedding_model != settings.embedding_signature


class ChunkOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    chunk_index: int
    page_number: int
    text: str


# ---------------------------------------------------------------------------
# Chat schemas
# ---------------------------------------------------------------------------


class AskIn(BaseModel):
    """Request body for submitting a question."""

    question: str
    session_id: int | None = None
    provider: str | None = None  # gemini | claude | openai (defaults to the session's or the server default)
    model: str | None = None

    @field_validator("question")
    @classmethod
    def check_question(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Question must not be empty")
        if len(v) > 2000:
            raise ValueError("Question must be at most 2000 characters")
        return v


class CitationOut(BaseModel):
    """A single source citation returned alongside an answer."""

    document_id: int
    filename: str
    page_number: int
    chunk_index: int
    excerpt: str


class AskOut(BaseModel):
    """Response from the /chat/ask endpoint."""

    answer: str
    citations: list[CitationOut]
    session_id: int
    chunks_retrieved: int
    provider: str | None = None
    model: str | None = None


class SessionOut(BaseModel):
    """Summary of a chat session (for listing)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    provider: str | None = None
    model: str | None = None
    created_at: datetime


class MessageOut(BaseModel):
    """A single chat message with optional citations."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    role: str
    content: str
    citations: list | None = None
    created_at: datetime


class SessionDetailOut(BaseModel):
    """Full chat session including message history."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    provider: str | None = None
    model: str | None = None
    created_at: datetime
    messages: list[MessageOut]


class SessionTitleUpdate(BaseModel):
    """Request body for updating a session title."""

    title: str

    @field_validator("title")
    @classmethod
    def check_title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Title must not be empty")
        if len(v) > 255:
            raise ValueError("Title must be at most 255 characters")
        return v



class ProviderOut(BaseModel):
    name: str
    label: str
    models: list[str]


class ModelsOut(BaseModel):
    """Chat providers/models that are configured on this server."""

    providers: list[ProviderOut]
    default_provider: str | None = None
    default_model: str | None = None


# Chat welcome screen (spec 002). The database is the only source of the text.
# Limits mirror data-model.md, Value object fields.
WelcomeBadge = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
WelcomeTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
WelcomeDescription = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
WelcomeQuestion = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class ChatWelcomeIn(BaseModel):
    """Strict input for PUT: every field required and non-empty."""

    badge: WelcomeBadge
    title: WelcomeTitle
    description: WelcomeDescription
    suggestions: list[WelcomeQuestion] = Field(min_length=1, max_length=6)


class ChatWelcomeOut(BaseModel):
    """Lenient output: a freshly seeded row has empty text until an admin saves it."""

    badge: Annotated[str, StringConstraints(strip_whitespace=True, max_length=40)] = ""
    title: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""
    suggestions: list[Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]] = Field(
        default_factory=list, max_length=6
    )
    updated_at: datetime | None = None


# Usage summary (spec 003, contracts/usage-api.md)
class UsageTotalsOut(BaseModel):
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float | None
    unpriced_calls: int


class UsageGroupOut(UsageTotalsOut):
    key: str | None
    label: str


class UsageSummaryOut(BaseModel):
    from_: date = Field(alias="from", serialization_alias="from")
    to: date
    group_by: str
    totals: UsageTotalsOut
    groups: list[UsageGroupOut]

    model_config = ConfigDict(populate_by_name=True)
