---
name: reindex-documents
description: Switch MultiDocsIASearch to a different embedding provider/model/dimension and re-index the documents. Use when the user changes EMBEDDING_PROVIDER, EMBEDDING_MODEL or EMBEDDING_DIM, or sees documents flagged "needs re-index".
user-invocable: true
---

# Change the embedding model and re-index

Why: all stored vectors must come from the same embedding model. A different provider/model/dimension makes old vectors unusable, so documents must be embedded again.

1. Confirm with the user which provider/model/dimension they want and that the matching API key is in `.env` (`GEMINI_API_KEY`, `OPENAI_API_KEY` or `VOYAGE_API_KEY`). `EMBEDDING_DIM` must be a size the model supports (check the provider docs). Claude has no embeddings API.
2. Edit `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL`, `EMBEDDING_DIM` in `.env` (never echo keys).
3. `docker compose up -d --force-recreate backend`. If the dimension changed, startup resizes the vector column and clears old chunks (documents stay listed, flagged `needs_reindex`).
4. Re-index as an admin: in the UI, Documents page -> "Re-index now"; or `POST /documents/reindex-all` (admin token). Documents are processed in the background; failed ones can be retried individually.
5. Verify: all documents reach `indexed` with no `needs_reindex` flag, and a test question returns citations.

If the original PDF is gone from `uploads`, the API answers 410 for that document: it must be uploaded again.
