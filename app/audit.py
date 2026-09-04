from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import TenantContext
from app.models import AccessAuditLog


async def write_audit(
    db: AsyncSession,
    ctx: TenantContext,
    action: str,
    resource_type: str,
    target_tenant_id: str,
    resource_id: UUID | None = None,
):
    actor_tenant_id = (
        ctx.parent_id if ctx.access_mode == "delegated" and ctx.parent_id else ctx.tenant_id
    )
    db.add(
        AccessAuditLog(
            actor_user_id=ctx.user_id,
            actor_tenant_id=actor_tenant_id,
            target_tenant_id=target_tenant_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            delegated=ctx.access_mode == "delegated",
        )
    )
