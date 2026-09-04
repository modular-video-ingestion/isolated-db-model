from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from uuid import UUID
from app.database import get_db
from app.auth import get_tenant_context, TenantContext
from app.models import AccessDelegation
from app.schemas import DelegationCreate, DelegationOut
from app.audit import write_audit

router = APIRouter(prefix="/delegations", tags=["delegations"])


@router.post("", response_model=DelegationOut, status_code=201)
async def create_delegation(
    body: DelegationCreate,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.tenant_type != "child" or ctx.access_mode == "delegated":
        raise HTTPException(status_code=403, detail="Only child tenants can manage delegations")
    expires_at = body.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="expires_at must be in the future")
    row = AccessDelegation(
        parent_user_id=body.parent_user_id,
        child_tenant_id=ctx.tenant_id,
        permission=body.permission,
        granted_by=ctx.user_id,
        expires_at=expires_at,
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    await write_audit(
        db, ctx, "create", "delegation", ctx.parent_id or ctx.tenant_id, row.id
    )
    return row


@router.get("", response_model=list[DelegationOut])
async def list_delegations(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.tenant_type != "child" or ctx.access_mode == "delegated":
        raise HTTPException(status_code=403, detail="Only child tenants can manage delegations")
    result = await db.execute(
        select(AccessDelegation).where(AccessDelegation.expires_at > func.now())
    )
    return result.scalars().all()


@router.delete("/{delegation_id}", status_code=204)
async def delete_delegation(
    delegation_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.tenant_type != "child" or ctx.access_mode == "delegated":
        raise HTTPException(status_code=403, detail="Only child tenants can manage delegations")
    result = await db.execute(select(AccessDelegation).where(AccessDelegation.id == delegation_id))
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Delegation not found")
    await write_audit(
        db, ctx, "revoke", "delegation", ctx.parent_id or ctx.tenant_id, row.id
    )
    await db.delete(row)
