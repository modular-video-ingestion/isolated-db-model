import uuid
from sqlalchemy import Column, Text, Boolean, ForeignKey, CheckConstraint, Enum as PgEnum
from sqlalchemy.dialects.postgresql import UUID, TIMESTAMP
from sqlalchemy.orm import DeclarativeBase, relationship
from sqlalchemy import text


class Base(DeclarativeBase):
    pass


tenant_type_enum = PgEnum("parent", "child", name="tenant_type", create_type=True)
tier_enum = PgEnum("free", "enterprise", name="tier", create_type=True)
permission_enum = PgEnum(
    "read_streams", "read_analytics", "manage_cameras",
    name="permission", create_type=True,
)


class Tenant(Base):
    __tablename__ = "tenants"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    parent_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=True)
    name = Column(Text, nullable=False)
    tenant_type = Column(tenant_type_enum, nullable=False)
    tier = Column(tier_enum, nullable=False)
    is_active = Column(Boolean, server_default=text("true"), nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False)

    parent = relationship("Tenant", remote_side=[id], back_populates="children")
    children = relationship("Tenant", back_populates="parent")
    cameras = relationship("Camera", back_populates="tenant")

    __table_args__ = (
        CheckConstraint(
            "(tenant_type = 'parent' AND parent_id IS NULL) OR "
            "(tenant_type = 'child' AND parent_id IS NOT NULL)",
            name="ck_tenant_hierarchy",
        ),
    )


class Camera(Base):
    __tablename__ = "cameras"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    name = Column(Text, nullable=False)
    rtsp_url = Column(Text, nullable=False)
    status = Column(Text, server_default=text("'offline'"), nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False)

    tenant = relationship("Tenant", back_populates="cameras")


class AccessDelegation(Base):
    __tablename__ = "access_delegations"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    parent_user_id = Column(UUID(as_uuid=True), nullable=False)
    child_tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id"), nullable=False)
    permission = Column(permission_enum, nullable=False)
    granted_by = Column(UUID(as_uuid=True), nullable=False)
    expires_at = Column(TIMESTAMP(timezone=True), nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False)


class AccessAuditLog(Base):
    __tablename__ = "access_audit_log"

    id = Column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    actor_user_id = Column(UUID(as_uuid=True), nullable=False)
    actor_tenant_id = Column(UUID(as_uuid=True), nullable=False)
    target_tenant_id = Column(UUID(as_uuid=True), nullable=False)
    action = Column(Text, nullable=False)
    resource_type = Column(Text, nullable=False)
    resource_id = Column(UUID(as_uuid=True), nullable=True)
    delegated = Column(Boolean, nullable=False)
    timestamp = Column(TIMESTAMP(timezone=True), server_default=text("now()"), nullable=False)
