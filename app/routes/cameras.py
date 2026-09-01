from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from uuid import UUID
from app.database import get_db
from app.auth import get_tenant_context, TenantContext
from app.models import Camera
from app.schemas import CameraCreate, CameraUpdate, CameraOut

router = APIRouter(prefix="/cameras", tags=["cameras"])


@router.post("", response_model=CameraOut, status_code=201)
async def create_camera(
    body: CameraCreate,
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_db),
):
    if ctx.tenant_type == "parent":
        raise HTTPException(status_code=403, detail="Parent tenants cannot own cameras")
    camera = Camera(
        tenant_id=ctx.tenant_id,
        name=body.name,
        rtsp_url=body.rtsp_url,
    )
    db.add(camera)
    await db.flush()
    await db.refresh(camera)
    return camera


@router.get("", response_model=list[CameraOut])
async def list_cameras(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Camera))
    return result.scalars().all()


@router.get("/{camera_id}", response_model=CameraOut)
async def get_camera(camera_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Camera).where(Camera.id == camera_id))
    camera = result.scalar_one_or_none()
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    return camera


@router.patch("/{camera_id}", response_model=CameraOut)
async def update_camera(
    camera_id: UUID,
    body: CameraUpdate,
    db: AsyncSession = Depends(get_db),
):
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
async def delete_camera(camera_id: UUID, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Camera).where(Camera.id == camera_id))
    camera = result.scalar_one_or_none()
    if not camera:
        raise HTTPException(status_code=404, detail="Camera not found")
    await db.delete(camera)
