from __future__ import annotations

import uuid

from pydantic import Field

from hisab.schemas._base import ApiModel


class ProjectCreate(ApiModel):
    code: str = Field(min_length=1, max_length=40, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1, max_length=80)
    color: str | None = None
    icon: str | None = None


class ProjectUpdate(ApiModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    color: str | None = None
    icon: str | None = None
    is_active: bool | None = None


class ProjectRead(ApiModel):
    id: uuid.UUID
    code: str
    name: str
    color: str | None = None
    icon: str | None = None
    is_active: bool
