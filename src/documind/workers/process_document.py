import asyncio
import uuid

import structlog
from sqlalchemy import select, update

from documind.core.database import async_session_factory
from documind.models.document import Document, DocumentStatus
from documind.services.rag_service import (
    chunk_text,
    embed_and_store_chunks,
    extract_text_with_pages,
)
from documind.services.storage_service import download_file
from documind.workers.celery_app import celery_app

logger = structlog.get_logger()


async def _process(document_id: str) -> dict[str, str]:
    doc_uuid = uuid.UUID(document_id)

    async with async_session_factory() as db:
        # Mark as processing
        await db.execute(
            update(Document)
            .where(Document.id == doc_uuid)
            .values(status=DocumentStatus.PROCESSING)
        )
        await db.commit()

        # Get document
        result = await db.execute(
            select(Document).where(Document.id == doc_uuid)
        )
        document = result.scalar_one()

        try:
            # Download PDF from R2
            logger.info("Downloading document", document_id=document_id)
            pdf_bytes = download_file(document.storage_key)

            # Extract text with page numbers
            logger.info("Extracting text", document_id=document_id)
            pages = extract_text_with_pages(pdf_bytes)

            if not pages:
                raise ValueError("no_extractable_text")

            # Update page count
            await db.execute(
                update(Document)
                .where(Document.id == doc_uuid)
                .values(page_count=len(pages))
            )
            await db.commit()

            # Chunk text
            logger.info("Chunking text", document_id=document_id, pages=len(pages))
            chunks = chunk_text(pages)

            # Embed and store
            logger.info("Embedding chunks", document_id=document_id, chunks=len(chunks))
            stored = await embed_and_store_chunks(
                db=db,
                document_id=doc_uuid,
                chunks=chunks,
            )

            # Mark as completed
            await db.execute(
                update(Document)
                .where(Document.id == doc_uuid)
                .values(status=DocumentStatus.COMPLETED)
            )
            await db.commit()

            logger.info(
                "Document processed successfully",
                document_id=document_id,
                chunks_stored=stored,
            )
            return {"status": "completed", "result": {"chunks": stored}}

        except Exception as e:
            error_reason = str(e)
            logger.error(
                "Document processing failed",
                document_id=document_id,
                error=error_reason,
            )
            await db.execute(
                update(Document)
                .where(Document.id == doc_uuid)
                .values(
                    status=DocumentStatus.FAILED,
                    error_reason=error_reason,
                )
            )
            await db.commit()
            return {"status": "failed", "error": error_reason}


@celery_app.task(name="documind.workers.process_document.process_document_task")
def process_document_task(document_id: str) -> dict[str, str]:
    return asyncio.run(_process(document_id))
