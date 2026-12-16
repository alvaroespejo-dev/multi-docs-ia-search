import logging

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings

log = logging.getLogger(__name__)

db_url = settings.database_url
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql+psycopg://", 1)
elif db_url.startswith("postgresql://") and not db_url.startswith("postgresql+"):
    db_url = db_url.replace("postgresql://", "postgresql+psycopg://", 1)

if db_url.startswith("sqlite"):
    from sqlalchemy.pool import StaticPool
    engine = create_engine(
        db_url,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
else:
    engine = create_engine(db_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Enable pgvector and create tables. Swap for Alembic migrations later."""
    from app import models  # noqa: F401  (registers tables on Base)

    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.create_all(bind=engine)
    if engine.dialect.name == "postgresql":
        _sync_embedding_dimension()
    from app.services.chat_welcome import seed_default

    with SessionLocal() as db:
        seed_default(db)


def _sync_embedding_dimension():
    """If EMBEDDING_DIM changed since the table was created, resize the vector column.

    Old vectors cannot be converted between dimensions, so existing chunks are dropped; the
    documents stay listed and are flagged `needs_reindex` until an admin re-indexes them.
    """
    with engine.begin() as conn:
        current = conn.execute(
            text(
                "SELECT a.atttypmod FROM pg_attribute a "
                "WHERE a.attrelid = 'document_chunks'::regclass "
                "AND a.attname = 'embedding' AND NOT a.attisdropped"
            )
        ).scalar()
        if current is not None and current != settings.embedding_dim:
            log.warning(
                "EMBEDDING_DIM changed (%s -> %s): clearing chunks and resizing the vector column. "
                "Re-index your documents.",
                current,
                settings.embedding_dim,
            )
            conn.execute(text("TRUNCATE TABLE document_chunks"))
            conn.execute(
                text(f"ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector({int(settings.embedding_dim)})")
            )
