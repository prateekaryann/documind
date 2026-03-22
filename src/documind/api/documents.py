import uuid

from fastapi import APIRouter, Depends, UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from documind.api.deps import get_current_tenant, get_db
from documind.core.exceptions import (
    CollectionNotFoundError,
    DocumentNotFoundError,
    UnsupportedFileTypeError,
)
from documind.models.collection import Collection
from documind.models.document import Document, DocumentStatus
from documind.models.tenant import Tenant
from documind.schemas.document import (
    DocumentListResponse,
    DocumentStatusResponse,
    DocumentUploadResponse,
)
from documind.services.document_service import upload_document
from documind.workers.process_document import process_document_task

router = APIRouter(
    prefix="/v1/collections/{collection_id}/documents",
    tags=["documents"],
)


@router.post("", status_code=202)
async def upload(
    collection_id: uuid.UUID,
    file: UploadFile,
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> DocumentUploadResponse:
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

    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise UnsupportedFileTypeError(file.content_type or "unknown")

    content = await file.read()
    document = await upload_document(
        db=db,
        collection_id=collection_id,
        filename=file.filename,
        content=content,
    )

    process_document_task.delay(document_id=str(document.id))

    return DocumentUploadResponse.model_validate(document)


@router.get("")
async def list_documents(
    collection_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> DocumentListResponse:
    # Verify collection belongs to tenant
    result = await db.execute(
        select(Collection).where(
            Collection.id == collection_id,
            Collection.tenant_id == tenant.id,
        )
    )
    if not result.scalar_one_or_none():
        raise CollectionNotFoundError(str(collection_id))

    result = await db.execute(
        select(Document).where(Document.collection_id == collection_id)
    )
    documents = result.scalars().all()
    count_result = await db.execute(
        select(func.count()).select_from(Document).where(
            Document.collection_id == collection_id
        )
    )
    count = count_result.scalar() or 0
    return DocumentListResponse(
        items=[DocumentStatusResponse.model_validate(d) for d in documents],
        count=count,
    )


@router.get("/{document_id}")
async def get_document(
    collection_id: uuid.UUID,
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> DocumentStatusResponse:
    # Verify collection belongs to tenant
    result = await db.execute(
        select(Collection).where(
            Collection.id == collection_id,
            Collection.tenant_id == tenant.id,
        )
    )
    if not result.scalar_one_or_none():
        raise CollectionNotFoundError(str(collection_id))

    result = await db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.collection_id == collection_id,
        )
    )
    document = result.scalar_one_or_none()
    if not document:
        raise DocumentNotFoundError(str(document_id))

    return DocumentStatusResponse.model_validate(document)


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    collection_id: uuid.UUID,
    document_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> None:
    # Verify collection belongs to tenant
    result = await db.execute(
        select(Collection).where(
            Collection.id == collection_id,
            Collection.tenant_id == tenant.id,
        )
    )
    if not result.scalar_one_or_none():
        raise CollectionNotFoundError(str(collection_id))

    result = await db.execute(
        delete(Document).where(
            Document.id == document_id,
            Document.collection_id == collection_id,
        ).returning(Document.id)
    )
    if result.scalar_one_or_none() is None:
        raise DocumentNotFoundError(str(document_id))
