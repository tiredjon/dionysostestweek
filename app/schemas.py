from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ProductCreate(BaseModel):
    sku: str = Field(min_length=1)
    name: str = Field(min_length=1)


class QtyIn(BaseModel):
    qty: int = Field(gt=0, strict=True)


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    sku: str
    name: str
    qty: int


class MovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: Literal["receive", "ship"]
    qty: int
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def mark_as_utc(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc)
