from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from documind.models.base import BaseModel


class Tenant(BaseModel):
    __tablename__ = "tenants"

    name: Mapped[str] = mapped_column(String(255), nullable=False)

    api_keys: Mapped[list["ApiKey"]] = relationship(back_populates="tenant")  # noqa: F821
    collections: Mapped[list["Collection"]] = relationship(back_populates="tenant")  # noqa: F821
