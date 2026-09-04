from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from app.database import get_db
from app.auth import get_tenant_context, TenantContext
from app.models import Camera
from app.schemas import CameraCreate, CameraUpdate, CameraOut
from app.audit import write_audit

router = APIRouter(prefix="/cameras", tags=["cameras"])


def _to_out(camera: Camera, ctx: TenantContext) -> CameraOut:
    hide_rtsp = ctx.access_mode == "delegated" and ctx.permission == "read_analytics"
    return CameraOut(
        id=camera.id,
        tenant_id=camera.tenant_id,
        name=camera.name,
        rtsp_url=None if hide_rtsp else camera.rtsp_url,
        status=camera.status,
        created_at=camera.created_at,
    )


def _require_manage(ctx: TenantContext):
    if ctx.tenant_type == "parent":
        raise HTTPException(status_code=403, detail="Parent tenants cannot own cameras")
    if ctx.access_mode == "delegated" and ctx.permission != "manage_cameras":
        raise HTTPException(status_code=403, detail="Delegated access cannot manage cameras")


@router.post("", response_model=CameraOut, status_code=201)
async def create_camera(
    body: CameraCreate,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    _require_manage(ctx)
    camera = Camera(
        tenant_id=ctx.tenant_id,
        name=body.name,
        rtsp_url=body.rtsp_url,
    )
    db.add(camera)
    await db.flush()
    await db.refresh(camera)
    return camera


@router.get("", response_model=list[CameraOut], response_model_exclude_none=True)
async def list_cameras(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Camera))
    cameras = result.scalars().all()
    if ctx.access_mode == "delegated":
        await write_audit(db, ctx, "list", "camera", ctx.tenant_id)
    return [_to_out(c, ctx) for c in cameras]


@router.get("/{camera_id}", response_model=CameraOut, response_model_exclude_none=True)
async def get_camera(
    camera_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Camera).where(Camera.id == camera_id))
    camera = result.scalar_one_or_none()
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    if ctx.access_mode == "delegated":
        await write_audit(db, ctx, "read", "camera", ctx.tenant_id, camera_id)
    return _to_out(camera, ctx)


@router.patch("/{camera_id}", response_model=CameraOut)
async def update_camera(
    camera_id: UUID,
    body: CameraUpdate,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    _require_manage(ctx)
    result = await db.execute(select(Camera).where(Camera.id == camera_id))
    camera = result.scalar_one_or_none()
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    if body.name is not None:
        camera.name = body.name
    if body.status is not None:
        camera.status = body.status
    await db.flush()
    await db.refresh(camera)
    return camera


@router.delete("/{camera_id}", status_code=204)
async def delete_camera(
    camera_id: UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    _require_manage(ctx)
    result = await db.execute(select(Camera).where(Camera.id == camera_id))
    camera = result.scalar_one_or_none()
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    await db.delete(camera)
