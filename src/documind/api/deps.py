from collections.abc import AsyncGenerator

from fastapi import Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from documind.core.config import settings
from documind.core.database import async_session_factory
from documind.core.exceptions import InvalidApiKeyError
from documind.core.security import verify_api_key
from documind.models.api_key import ApiKey
from documind.models.tenant import Tenant


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_current_tenant(
    x_api_key: str = Header(..., alias="X-API-Key"),
) -> Tenant:
    if x_api_key == settings.admin_api_key:
        return Tenant(name="admin")

    async with async_session_factory() as session:
        result = await session.execute(
            select(ApiKey).where(ApiKey.is_active.is_(True))
        )
        api_keys = result.scalars().all()

        for api_key in api_keys:
            if verify_api_key(x_api_key, api_key.key_hash):
                tenant_result = await session.execute(
                    select(Tenant).where(Tenant.id == api_key.tenant_id)
                )
                tenant = tenant_result.scalar_one_or_none()
                if tenant:
                    return tenant

    raise InvalidApiKeyError()
