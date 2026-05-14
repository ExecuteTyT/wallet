from __future__ import annotations

import uuid

from fastapi import APIRouter, status
from sqlalchemy import select

from hisab.deps import AuthedSession
from hisab.errors import ApiError
from hisab.models import Project
from hisab.schemas import ProjectCreate, ProjectRead, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectRead])
async def list_projects(ctx: AuthedSession, include_inactive: bool = False):
    session, _ = ctx
    stmt = select(Project).order_by(Project.created_at)
    if not include_inactive:
        stmt = stmt.where(Project.is_active.is_(True))
    rows = (await session.scalars(stmt)).all()
    return [ProjectRead.model_validate(r) for r in rows]


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
async def create_project(payload: ProjectCreate, ctx: AuthedSession):
    session, current = ctx
    existing = await session.scalar(
        select(Project).where(Project.code == payload.code)
    )
    if existing is not None:
        raise ApiError(409, "CONFLICT", "project code already exists")
    p = Project(
        user_id=current.user.id,
        code=payload.code,
        name=payload.name,
        color=payload.color or "#3b82f6",
        icon=payload.icon,
    )
    session.add(p)
    await session.flush()
    await session.refresh(p)
    return ProjectRead.model_validate(p)


@router.patch("/{project_id}", response_model=ProjectRead)
async def update_project(project_id: uuid.UUID, payload: ProjectUpdate, ctx: AuthedSession):
    session, _ = ctx
    p = await session.scalar(select(Project).where(Project.id == project_id))
    if p is None:
        raise ApiError(404, "NOT_FOUND", "project not found")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(p, k, v)
    await session.flush()
    await session.refresh(p)
    return ProjectRead.model_validate(p)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_project(project_id: uuid.UUID, ctx: AuthedSession):
    session, _ = ctx
    p = await session.scalar(select(Project).where(Project.id == project_id))
    if p is None:
        raise ApiError(404, "NOT_FOUND", "project not found")
    p.is_active = False
    await session.flush()
    return None
