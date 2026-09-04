from pydantic import BaseModel
from typing import Optional, Literal
from uuid import UUID
from datetime import datetime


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
    rtsp_url: Optional[str] = None
    status: str
    created_at: datetime

    class Config:
        from_attributes = True


class DelegationCreate(BaseModel):
    parent_user_id: UUID
    permission: Literal["read_streams", "read_analytics", "manage_cameras"]
    expires_at: datetime


class DelegationOut(BaseModel):
    id: UUID
    parent_user_id: UUID
    child_tenant_id: UUID
    permission: str
    granted_by: UUID
    expires_at: datetime
    created_at: datetime

    class Config:
        from_attributes = True


class AuditLogOut(BaseModel):
    id: UUID
    actor_user_id: UUID
    actor_tenant_id: UUID
    target_tenant_id: UUID
    action: str
    resource_type: str
    resource_id: Optional[UUID]
    delegated: bool
    timestamp: datetime

    class Config:
        from_attributes = True
