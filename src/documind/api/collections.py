import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from documind.api.deps import get_current_tenant, get_db
from documind.core.config import settings
from documind.core.exceptions import CollectionNotFoundError
from documind.models.collection import Collection
from documind.models.tenant import Tenant
from documind.schemas.collection import (
    CollectionCreate,
    CollectionListResponse,
    CollectionResponse,
)

router = APIRouter(prefix="/v1/collections", tags=["collections"])


@router.post("", status_code=201)
async def create_collection(
    body: CollectionCreate,
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> CollectionResponse:
    collection = Collection(
        tenant_id=tenant.id,
        name=body.name,
        embedding_model=settings.embedding_model,
    )
    db.add(collection)
    await db.flush()
    await db.refresh(collection)
    return CollectionResponse.model_validate(collection)


@router.get("")
async def list_collections(
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> CollectionListResponse:
    result = await db.execute(
        select(Collection).where(Collection.tenant_id == tenant.id)
    )
    collections = result.scalars().all()
    count_result = await db.execute(
        select(func.count()).select_from(Collection).where(
            Collection.tenant_id == tenant.id
        )
    )
    count = count_result.scalar() or 0
    return CollectionListResponse(
        items=[CollectionResponse.model_validate(c) for c in collections],
        count=count,
    )


@router.delete("/{collection_id}", status_code=204)
async def delete_collection(
    collection_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> None:
    result = await db.execute(
        delete(Collection).where(
            Collection.id == collection_id,
            Collection.tenant_id == tenant.id,
        ).returning(Collection.id)
    )
    if result.scalar_one_or_none() is None:
        raise CollectionNotFoundError(str(collection_id))
