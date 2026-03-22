from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from documind.api.deps import get_current_tenant, get_db
from documind.models.collection import Collection
from documind.models.document import Document
from documind.models.tenant import Tenant
from documind.schemas.usage import UsageResponse

router = APIRouter(prefix="/v1/usage", tags=["usage"])


@router.get("")
async def get_usage(
    db: AsyncSession = Depends(get_db),
    tenant: Tenant = Depends(get_current_tenant),
) -> UsageResponse:
    collections_count = await db.execute(
        select(func.count()).select_from(Collection).where(
            Collection.tenant_id == tenant.id
        )
    )
    documents_count = await db.execute(
        select(func.count())
        .select_from(Document)
        .join(Collection)
        .where(Collection.tenant_id == tenant.id)
    )
    return UsageResponse(
        total_queries=0,  # TODO: track in Phase 2
        total_uploads=documents_count.scalar() or 0,
        total_documents=documents_count.scalar() or 0,
        total_collections=collections_count.scalar() or 0,
    )
