import json
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from documind.api.deps import get_current_tenant, get_db
from documind.core.exceptions import CollectionNotFoundError
from documind.models.collection import Collection
from documind.models.tenant import Tenant
from documind.schemas.ask import AskRequest
from documind.services.llm_provider import get_llm_provider
from documind.services.rag_service import retrieve_relevant_chunks

router = APIRouter(prefix="/v1", tags=["ask"])


async def _stream_response(
    question: str,
    collection_id: str,
    db: AsyncSession,
    tenant: Tenant,
) -> AsyncGenerator[dict[str, str], None]:
    # Verify collection belongs to tenant
    result = await db.execute(
        select(Collection).where(
            Collection.id == collection_id,
            Collection.tenant_id == tenant.id,
        )
    )
    collection = result.scalar_one_or_none()
    if not collection:
        raise CollectionNotFoundError(str(collection_id))

    chunks = await retrieve_relevant_chunks(
        db=db,
        collection_id=collection_id,
        question=question,
    )

    if not chunks:
        yield {
            "event": "error",
            "data": json.dumps(
                {
                    "error": {
                        "code": "insufficient_context",
                        "message": "No relevant context found to answer the question",
                    }
                }
            ),
        }
        return

    provider = get_llm_provider()
    citations = []

    async for token in provider.stream_completion(question=question, chunks=chunks):
        yield {"event": "token", "data": json.dumps({"content": token})}

    for chunk in chunks:
        citations.append(
            {
                "document": chunk["document_name"],
                "page": chunk["page_number"],
                "text": chunk["content"][:200],
            }
        )

    yield {
        "event": "citation",
        "data": json.dumps({"citations": citations}),
    }
    yield {"event": "done", "data": json.dumps({"status": "complete"})}


@router.post("/ask")
async def ask_question(
    body: AskRequest,
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> EventSourceResponse:
    return EventSourceResponse(
        _stream_response(
            question=body.question,
            collection_id=str(body.collection_id),
            db=db,
            tenant=tenant,
        )
    )
