from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
from app.database import admin_session, get_db
from app.auth import get_tenant_context, TenantContext, create_jwt
from app.models import Tenant
from app.schemas import TenantOut
import time

router = APIRouter(prefix="/organizations", tags=["organizations"])


class OrgCreate(BaseModel):
    name: str
    tier: str = "free"


class ChildTenantCreate(BaseModel):
    name: str
    tier: str = "free"


class OrgResponse(BaseModel):
    tenant: TenantOut
    token: str


@router.post("", response_model=OrgResponse, status_code=201)
async def create_organization(body: OrgCreate):
    async with admin_session() as session:
        async with session.begin():
            tenant = Tenant(
                name=body.name,
                tenant_type="parent",
                tier=body.tier,
            )
            session.add(tenant)
            await session.flush()
            await session.refresh(tenant)

            token = create_jwt({
                "sub": f"admin-{tenant.id}",
                "tenant_id": str(tenant.id),
                "tenant_type": "parent",
                "parent_id": None,
                "access_mode": "normal",
                "exp": int(time.time()) + 86400,
            })
            return OrgResponse(tenant=tenant, token=token)


@router.post("/tenants", response_model=OrgResponse, status_code=201)
async def create_child_tenant(
    body: ChildTenantCreate,
    ctx: TenantContext = Depends(get_tenant_context),
):
    if ctx.tenant_type != "parent":
        raise HTTPException(status_code=403, detail="Only parent tenants can create child tenants")

    async with admin_session() as session:
        async with session.begin():
            parent = await session.execute(
                select(Tenant).where(Tenant.id == ctx.tenant_id)
            )
            if not parent.scalar_one_or_none():
                raise HTTPException(status_code=404, detail="Parent tenant not found")

            child = Tenant(
                name=body.name,
                tenant_type="child",
                tier=body.tier,
                parent_id=ctx.tenant_id,
            )
            session.add(child)
            await session.flush()
            await session.refresh(child)

            token = create_jwt({
                "sub": f"admin-{child.id}",
                "tenant_id": str(child.id),
                "tenant_type": "child",
                "parent_id": str(ctx.tenant_id),
                "access_mode": "normal",
                "exp": int(time.time()) + 86400,
            })
            return OrgResponse(tenant=child, token=token)
