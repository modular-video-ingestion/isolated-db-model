from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models import AccessAuditLog
from app.schemas import AuditLogOut

router = APIRouter(prefix="/audit-log", tags=["audit"])


@router.get("", response_model=list[AuditLogOut])
async def list_audit_log(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(AccessAuditLog).order_by(AccessAuditLog.timestamp)
    )
    return result.scalars().all()
