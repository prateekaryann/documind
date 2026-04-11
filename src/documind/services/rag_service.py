import uuid
from typing import Any

import fitz
import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from documind.core.config import settings
from documind.models.chunk import Chunk
from documind.models.document import Document
from documind.services.llm_provider import get_llm_provider

logger = structlog.get_logger()


def extract_text_with_pages(pdf_bytes: bytes) -> list[dict[str, Any]]:
    pages = []
    with fitz.open(stream=pdf_bytes, filetype="pdf") as doc:
        for page_num, page in enumerate(doc, start=1):
            text = page.get_text()
            if text.strip():
                pages.append({"page_number": page_num, "text": text})
    return pages


def chunk_text(
    pages: list[dict[str, Any]],
    chunk_size: int = settings.default_chunk_size,
    chunk_overlap: int = settings.default_chunk_overlap,
) -> list[dict[str, Any]]:
    chunks = []
    chunk_index = 0

    for page in pages:
        text = page["text"]
        page_number = page["page_number"]

        # Split by paragraphs first, then by size
        paragraphs = text.split("\n\n")
        current_chunk = ""

        for paragraph in paragraphs:
            paragraph = paragraph.strip()
            if not paragraph:
                continue

            if len(current_chunk) + len(paragraph) > chunk_size and current_chunk:
                chunks.append(
                    {
                        "content": current_chunk.strip(),
                        "page_number": page_number,
                        "chunk_index": chunk_index,
                    }
                )
                chunk_index += 1
                # Keep overlap
                words = current_chunk.split()
                overlap_words = words[-chunk_overlap:] if len(words) > chunk_overlap else words
                current_chunk = " ".join(overlap_words) + " " + paragraph
            else:
                current_chunk = current_chunk + "\n\n" + paragraph if current_chunk else paragraph

        if current_chunk.strip():
            chunks.append(
                {
                    "content": current_chunk.strip(),
                    "page_number": page_number,
                    "chunk_index": chunk_index,
                }
            )
            chunk_index += 1

    return chunks


async def embed_and_store_chunks(
    db: AsyncSession,
    document_id: uuid.UUID,
    chunks: list[dict[str, Any]],
) -> int:
    provider = get_llm_provider()
    texts = [c["content"] for c in chunks]
    embeddings = await provider.embed_texts(texts)

    for chunk_data, embedding in zip(chunks, embeddings):
        chunk = Chunk(
            document_id=document_id,
            content=chunk_data["content"],
            page_number=chunk_data["page_number"],
            chunk_index=chunk_data["chunk_index"],
            embedding=embedding,
        )
        db.add(chunk)

    await db.flush()
    return len(chunks)


async def retrieve_relevant_chunks(
    db: AsyncSession,
    collection_id: str,
    question: str,
    top_k: int = settings.default_top_k,
    threshold: float = settings.default_relevance_threshold,
) -> list[dict[str, Any]]:
    provider = get_llm_provider()
    question_embedding = (await provider.embed_texts([question]))[0]

    # Use pgvector cosine distance for similarity search
    result = await db.execute(
        select(
            Chunk.content,
            Chunk.page_number,
            Chunk.document_id,
            text("1 - (chunks.embedding <=> :embedding) as similarity"),
        )
        .join(Document)
        .where(Document.collection_id == uuid.UUID(collection_id))
        .params(embedding=str(question_embedding))
        .order_by(text("similarity DESC"))
        .limit(top_k)
    )

    rows = result.all()
    relevant = []
    for row in rows:
        similarity = row.similarity if hasattr(row, "similarity") else row[-1]
        if similarity >= threshold:
            # Get document name
            doc_result = await db.execute(
                select(Document.filename).where(Document.id == row.document_id)
            )
            doc_name = doc_result.scalar() or "unknown"
            relevant.append(
                {
                    "content": row.content,
                    "page_number": row.page_number,
                    "document_name": doc_name,
                    "similarity": similarity,
                }
            )

    logger.info(
        "Retrieved chunks",
        collection_id=collection_id,
        total_found=len(rows),
        above_threshold=len(relevant),
    )
    return relevant
