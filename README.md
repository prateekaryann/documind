# DocuMind — RAG Document Q&A API

Production-grade RAG (Retrieval-Augmented Generation) API that accepts PDF uploads, processes them into chunked embeddings, and exposes an `/ask` endpoint that returns LLM-generated answers with cited sources and page numbers.

## Tech Stack

- **FastAPI** + Pydantic v2 — async API with auto-generated OpenAPI docs
- **PostgreSQL** + pgvector — relational data + vector embeddings in one database
- **Celery** + Redis — async document processing pipeline
- **OpenAI / Anthropic** — LLM provider abstraction with streaming
- **Cloudflare R2** — S3-compatible document storage
- **Docker Compose** — one-command local development

## Quick Start

```bash
# Clone and setup
git clone https://github.com/prateekaryann/documind.git
cd documind
cp .env.example .env  # Edit with your API keys

# Start all services
docker compose up -d

# Run migrations
uv run alembic upgrade head

# Start API (dev mode)
uv run uvicorn documind.main:app --reload

# Start worker (separate terminal)
uv run celery -A documind.workers.celery_app worker --loglevel=info
```

## API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| `POST` | `/v1/collections` | Create a document collection |
| `GET` | `/v1/collections` | List collections |
| `DELETE` | `/v1/collections/{id}` | Delete a collection |
| `POST` | `/v1/collections/{id}/documents` | Upload a PDF |
| `GET` | `/v1/collections/{id}/documents` | List documents |
| `GET` | `/v1/collections/{id}/documents/{doc_id}` | Get document status |
| `DELETE` | `/v1/collections/{id}/documents/{doc_id}` | Delete a document |
| `POST` | `/v1/ask` | Ask a question (SSE streaming) |
| `GET` | `/v1/usage` | Get usage stats |
| `GET` | `/health` | Health check |

## Key Features

- **Multi-tenant** — API key scoped collections with full data isolation
- **Streaming responses** — Server-Sent Events for real-time Q&A
- **Source citations** — Page-level references for every answer
- **Rate limiting** — Redis-backed per-key limits with standard headers
- **Async processing** — Celery pipeline: parse → chunk → embed → store

## Architecture

```
HTTP Request → Rate Limit → Auth → Router → Service → DB/LLM/Storage
                                                  ↓
Document Upload → Celery Task → PDF Parse → Chunk → Embed → pgvector
```

## License

MIT
