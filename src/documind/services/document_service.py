import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from documind.models.document import Document, DocumentStatus
from documind.services.storage_service import upload_file


async def upload_document(
    db: AsyncSession,
    collection_id: uuid.UUID,
    filename: str,
    content: bytes,
) -> Document:
    storage_key = upload_file(content=content, filename=filename)

    document = Document(
        collection_id=collection_id,
        filename=filename,
        storage_key=storage_key,
        status=DocumentStatus.QUEUED,
    )
    db.add(document)
    await db.flush()
    await db.refresh(document)
    return document
