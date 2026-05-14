from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status
from sqlalchemy import select

from hisab.deps import AuthedSession
from hisab.errors import ApiError
from hisab.models import Category
from hisab.schemas import CategoryCreate, CategoryRead, CategoryUpdate

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryRead])
async def list_categories(
    ctx: AuthedSession,
    kind: str | None = Query(default=None, pattern="^(income|expense)$"),
    include_archived: bool = False,
):
    session, _ = ctx
    stmt = select(Category).order_by(Category.sort_order, Category.name)
    if kind is not None:
        stmt = stmt.where(Category.kind == kind)
    if not include_archived:
        stmt = stmt.where(Category.is_archived.is_(False))
    rows = (await session.scalars(stmt)).all()
    return [CategoryRead.model_validate(r) for r in rows]


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
async def create_category(payload: CategoryCreate, ctx: AuthedSession):
    session, current = ctx
    cat = Category(
        user_id=current.user.id,
        name=payload.name,
        kind=payload.kind,
        parent_id=payload.parent_id,
        icon=payload.icon,
        color=payload.color or "#64748b",
        sort_order=payload.sort_order,
    )
    session.add(cat)
    await session.flush()
    await session.refresh(cat)
    return CategoryRead.model_validate(cat)


@router.patch("/{category_id}", response_model=CategoryRead)
async def update_category(category_id: uuid.UUID, payload: CategoryUpdate, ctx: AuthedSession):
    session, _ = ctx
    cat = await session.scalar(select(Category).where(Category.id == category_id))
    if cat is None:
        raise ApiError(404, "NOT_FOUND", "category not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(cat, k, v)
    await session.flush()
    await session.refresh(cat)
    return CategoryRead.model_validate(cat)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_category(category_id: uuid.UUID, ctx: AuthedSession):
    session, _ = ctx
    cat = await session.scalar(select(Category).where(Category.id == category_id))
    if cat is None:
        raise ApiError(404, "NOT_FOUND", "category not found")
    cat.is_archived = True
    await session.flush()
    return None
