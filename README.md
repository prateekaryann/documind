# DocuMind — RAG Document Q&A API

[![CI](https://github.com/prateekaryann/documind/actions/workflows/ci.yml/badge.svg)](https://github.com/prateekaryann/documind/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Python 3.12+](https://img.shields.io/badge/python-3.12+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.135+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Code style: Ruff](https://img.shields.io/badge/code%20style-ruff-000000.svg)](https://github.com/astral-sh/ruff)

Production-grade **Retrieval-Augmented Generation** API. Upload PDFs, get chunked embeddings stored in pgvector, and ask questions via a streaming `/ask` endpoint that returns LLM-generated answers with page-level source citations.

Built as a reference implementation for multi-tenant RAG services on top of a single-database (PostgreSQL + pgvector) architecture — no separate vector store required.

## Why this exists

Most "RAG in an afternoon" tutorials skip the parts that matter in production: auth, rate limiting, async document processing, streaming responses, source citations, multi-tenancy, and observability. DocuMind is opinionated about all of them.

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| API framework | **FastAPI** + Pydantic v2 | Async, auto-generated OpenAPI, type-safe |
| Primary datastore | **PostgreSQL** + [pgvector](https://github.com/pgvector/pgvector) | Relational data + vector embeddings in one DB; simpler ops than Pinecone/Weaviate |
| Async queue | **Celery** + Redis | Battle-tested async pipeline for parse → chunk → embed → store |
| LLM provider | **OpenAI / Anthropic** | Abstracted behind a provider interface with streaming |
| Object storage | **Cloudflare R2** (S3-compatible) | Cheap, no egress fees |
| Package mgmt | **uv** | Fast, reproducible, single lockfile |
| Dev env | **Docker Compose** | One command brings up Postgres + Redis + API + worker |

## Architecture

```
                           ┌─────────────────────────┐
  ┌──────────┐   HTTP      │  FastAPI                │
  │  Client  │ ──────────▶ │  ├─ Rate limiter (Redis)│
  └──────────┘             │  ├─ API key auth        │
                           │  └─ Router → Service    │
                           └───────────┬─────────────┘
                                       │
                  ┌────────────────────┼────────────────────┐
                  ▼                    ▼                    ▼
          ┌───────────────┐   ┌────────────────┐   ┌────────────────┐
          │  PostgreSQL   │   │  Celery worker │   │ LLM provider   │
          │  + pgvector   │◀──│  parse→chunk   │   │ OpenAI /       │
          │               │   │  →embed→store  │   │ Anthropic      │
          └───────────────┘   └────────┬───────┘   └────────────────┘
                                       │
                                       ▼
                             ┌──────────────────┐
                             │  R2 / S3 storage │
                             └──────────────────┘
```

**Request path** — `HTTP → Rate limit → Auth → Router → Service → DB/LLM/Storage`
**Ingestion path** — `Upload → Celery task → PDF parse → Chunk → Embed → pgvector`
**Query path** — `/ask → Retrieve top-k chunks → LLM with context → SSE stream with citations`

## Key features

- **Multi-tenant** — API key–scoped collections with full data isolation at the query layer
- **Streaming responses** — Server-Sent Events for real-time Q&A
- **Source citations** — Page-level references for every generated answer
- **Rate limiting** — Redis-backed per-key limits with standard `X-RateLimit-*` headers
- **Async ingestion** — Celery pipeline: `parse → chunk → embed → store` with retries
- **Observability** — Structured logs via structlog, health + usage endpoints
- **Typed end to end** — Pydantic v2, SQLAlchemy 2 async, mypy strict on `src/`

## Quick start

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

Open http://localhost:8000/docs for the Swagger UI.

## API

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

## Development

```bash
# Lint + format check + typecheck (same as CI)
uv run ruff check .
uv run ruff format --check .
uv run mypy src

# Tests
uv run pytest -q
```

CI runs on every push and PR: lint, format check, mypy, and pytest against Postgres + Redis containers. See [`.github/workflows/ci.yml`](.github/workflows/ci.yml).

## Project layout

```
src/documind/
  api/         FastAPI routers
  services/    Business logic (collections, documents, ask, usage)
  workers/     Celery tasks (parse, chunk, embed, store)
alembic/       Database migrations
tests/         Pytest suite (mirrors src layout)
```

## Roadmap

- [ ] Hybrid search (BM25 + vector)
- [ ] Per-collection reranker config
- [ ] Metadata filtering on retrieval
- [ ] Streaming ingestion progress over WebSocket
- [ ] Evals harness (RAGAS-style)

## License

MIT — see [LICENSE](./LICENSE).

---

Built by [Prateek Aryan](https://github.com/prateekaryann) — [portfolio](https://prateekaryann.github.io/portfolio) · [linkedin](https://linkedin.com/in/prateek-aryan)
