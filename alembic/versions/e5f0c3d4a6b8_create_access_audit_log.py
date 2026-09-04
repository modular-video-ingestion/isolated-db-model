"""create access_audit_log table and RLS

Revision ID: e5f0c3d4a6b8
Revises: d4e9b2c3f5a7
Create Date: 2026-09-04
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "e5f0c3d4a6b8"
down_revision: Union[str, Sequence[str], None] = "d4e9b2c3f5a7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "access_audit_log",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("actor_user_id", sa.UUID(), nullable=False),
        sa.Column("actor_tenant_id", sa.UUID(), nullable=False),
        sa.Column("target_tenant_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("resource_type", sa.Text(), nullable=False),
        sa.Column("resource_id", sa.UUID(), nullable=True),
        sa.Column("delegated", sa.Boolean(), nullable=False),
        sa.Column("timestamp", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute("GRANT SELECT, INSERT ON access_audit_log TO app_user;")
    op.execute("ALTER TABLE access_audit_log ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE access_audit_log FORCE ROW LEVEL SECURITY;")
    op.execute("""
        CREATE POLICY audit_actor_or_target ON access_audit_log
        FOR ALL
        USING (
            actor_tenant_id = current_setting('app.current_tenant', true)::uuid
            OR target_tenant_id = current_setting('app.current_tenant', true)::uuid
        )
        WITH CHECK (
            actor_tenant_id = current_setting('app.current_tenant', true)::uuid
            OR target_tenant_id = current_setting('app.current_tenant', true)::uuid
        );
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS audit_actor_or_target ON access_audit_log;")
    op.execute("ALTER TABLE access_audit_log DISABLE ROW LEVEL SECURITY;")
    op.execute("REVOKE ALL ON access_audit_log FROM app_user;")
    op.drop_table("access_audit_log")
