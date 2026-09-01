from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime


class TenantCreate(BaseModel):
    name: str
    tenant_type: str
    tier: str
    parent_id: Optional[UUID] = None


class TenantOut(BaseModel):
    id: UUID
    parent_id: Optional[UUID]
    name: str
    tenant_type: str
    tier: str
    is_active: bool
    created_at: datetime

    class Config:
        from_attributes = True


class CameraCreate(BaseModel):
    name: str
    rtsp_url: str


class CameraUpdate(BaseModel):
    name: Optional[str] = None
    status: Optional[str] = None


class CameraOut(BaseModel):
    id: UUID
    tenant_id: UUID
    name: str
    rtsp_url: str
    status: str
    created_at: datetime

    class Config:
        from_attributes = True
