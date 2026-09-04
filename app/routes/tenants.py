from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from pydantic import BaseModel
from uuid import UUID
import time
from app.database import get_db, admin_session
from app.auth import get_tenant_context, TenantContext, create_jwt
from app.models import Tenant, AccessDelegation
from app.schemas import TenantOut

router = APIRouter(prefix="/tenants", tags=["tenants"])


class AssumeRoleOut(BaseModel):
    token: str


@router.get("/me", response_model=TenantOut)
async def get_current_tenant(
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Tenant))
    tenant = result.scalar_one_or_none()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found")
    return tenant


@router.post("/{child_id}/assume-role", response_model=AssumeRoleOut)
async def assume_role(
    child_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
):
    if ctx.tenant_type != "parent":
        raise HTTPException(status_code=403, detail="Only parent tenants can assume a child role")

    async with admin_session() as session:
        async with session.begin():
            result = await session.execute(select(Tenant).where(Tenant.id == child_id))
            child = result.scalar_one_or_none()
            if not child or str(child.parent_id) != ctx.tenant_id:
                raise HTTPException(status_code=403, detail="Not the parent of this tenant")

            result = await session.execute(
                select(AccessDelegation).where(
                    AccessDelegation.child_tenant_id == child_id,
                    AccessDelegation.parent_user_id == ctx.user_id,
                    AccessDelegation.expires_at > func.now(),
                )
            )
            grants = result.scalars().all()
            if not grants:
                raise HTTPException(status_code=403, detail="No active delegation")

            rank = {"read_analytics": 0, "read_streams": 1, "manage_cameras": 2}
            permission = max(grants, key=lambda g: rank.get(str(g.permission), -1)).permission
            permission = str(permission)

            token = create_jwt({
                "sub": ctx.user_id,
                "tenant_id": str(child_id),
                "tenant_type": "child",
                "parent_id": ctx.tenant_id,
                "access_mode": "delegated",
                "delegated_tenant": str(child_id),
                "original_tenant_id": ctx.tenant_id,
                "permission": permission,
                "exp": int(time.time()) + 900,
            })
            return AssumeRoleOut(token=token)
