"""create access_delegations table and RLS

Revision ID: c3d8a1b2e4f6
Revises: a78c4201444a
Create Date: 2026-09-03
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "c3d8a1b2e4f6"
down_revision: Union[str, Sequence[str], None] = "a78c4201444a"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE TYPE permission AS ENUM ('read_streams', 'read_analytics', 'manage_cameras');")
    op.create_table(
        "access_delegations",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("parent_user_id", sa.UUID(), nullable=False),
        sa.Column("child_tenant_id", sa.UUID(), nullable=False),
        sa.Column(
            "permission",
            postgresql.ENUM(
                "read_streams", "read_analytics", "manage_cameras",
                name="permission", create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("granted_by", sa.UUID(), nullable=False),
        sa.Column("expires_at", postgresql.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["child_tenant_id"], ["tenants.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute("GRANT USAGE ON TYPE permission TO app_user;")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON access_delegations TO app_user;")
    op.execute("ALTER TABLE access_delegations ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE access_delegations FORCE ROW LEVEL SECURITY;")
    op.execute("""
        CREATE POLICY delegations_child_isolation ON access_delegations
        FOR ALL
        USING (child_tenant_id = current_setting('app.current_tenant', true)::uuid)
        WITH CHECK (child_tenant_id = current_setting('app.current_tenant', true)::uuid);
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS delegations_child_isolation ON access_delegations;")
    op.execute("ALTER TABLE access_delegations DISABLE ROW LEVEL SECURITY;")
    op.execute("REVOKE ALL ON access_delegations FROM app_user;")
    op.execute("REVOKE USAGE ON TYPE permission FROM app_user;")
    op.drop_table("access_delegations")
    op.execute("DROP TYPE permission;")
