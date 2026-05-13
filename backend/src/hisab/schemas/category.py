from __future__ import annotations

import uuid
from typing import Literal

from pydantic import Field

from hisab.schemas._base import ApiModel

CategoryKind = Literal["income", "expense"]


class CategoryCreate(ApiModel):
    name: str = Field(min_length=1, max_length=80)
    kind: CategoryKind
    parent_id: uuid.UUID | None = None
    icon: str | None = None
    color: str | None = None
    sort_order: int = 0


class CategoryUpdate(ApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    icon: str | None = None
    color: str | None = None
    is_archived: bool | None = None
    sort_order: int | None = None


class CategoryRead(ApiModel):
    id: uuid.UUID
    name: str
    kind: CategoryKind
    parent_id: uuid.UUID | None = None
    icon: str | None = None
    color: str | None = None
    is_archived: bool
    sort_order: int
