"""
Admin routes — user management, audit logs, system health.
"""

from typing import List, Optional
from pydantic import BaseModel, EmailStr
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from auth.security import get_current_user_id, require_role, hash_password
from core.database import get_db
from models.orm import User, AuditLog, Dataset, MLModel, Pipeline

router = APIRouter()


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    is_active: bool
    roles: str
    created_at: str
    model_config = {"from_attributes": True}

    def model_post_init(self, __context):
        if hasattr(self, "created_at") and not isinstance(self.created_at, str):
            self.created_at = self.created_at.isoformat()


class CreateUserRequest(BaseModel):
    email: EmailStr
    full_name: str
    password: str
    roles: str = "viewer"


@router.get("/users", response_model=List[UserResponse])
async def list_users(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_role("admin", "superuser")),
):
    result = await db.execute(select(User).order_by(User.created_at.desc()))
    return [UserResponse.model_validate(u) for u in result.scalars().all()]


@router.post("/users", response_model=UserResponse, status_code=201)
async def create_user(
    body: CreateUserRequest,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_role("admin", "superuser")),
):
    existing = await db.execute(select(User).where(User.email == body.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        email=body.email,
        full_name=body.full_name,
        hashed_password=hash_password(body.password),
        roles=body.roles,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.patch("/users/{user_id}/roles")
async def update_roles(
    user_id: str,
    roles: str,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_role("admin", "superuser")),
):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.roles = roles
    await db.commit()
    return {"user_id": user_id, "roles": roles}


@router.get("/audit-logs")
async def list_audit_logs(
    limit: int = 100,
    resource_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_role("admin", "superuser")),
):
    query = select(AuditLog).order_by(AuditLog.timestamp.desc()).limit(limit)
    if resource_type:
        query = query.where(AuditLog.resource_type == resource_type)
    result = await db.execute(query)
    logs = result.scalars().all()
    return [
        {
            "id": l.id,
            "user_id": l.user_id,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "timestamp": l.timestamp.isoformat(),
        }
        for l in logs
    ]


@router.get("/stats")
async def platform_stats(
    db: AsyncSession = Depends(get_db),
    _: str = Depends(require_role("admin", "superuser", "analyst")),
):
    dataset_count = (await db.execute(select(func.count(Dataset.id)))).scalar()
    model_count = (await db.execute(select(func.count(MLModel.id)))).scalar()
    pipeline_count = (await db.execute(select(func.count(Pipeline.id)))).scalar()
    user_count = (await db.execute(select(func.count(User.id)))).scalar()
    return {
        "datasets": dataset_count,
        "models": model_count,
        "pipelines": pipeline_count,
        "users": user_count,
    }
