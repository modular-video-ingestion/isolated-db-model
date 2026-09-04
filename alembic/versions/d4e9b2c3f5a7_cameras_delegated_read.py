"""add cameras delegated read RLS policy

Revision ID: d4e9b2c3f5a7
Revises: c3d8a1b2e4f6
Create Date: 2026-09-03
"""
from typing import Sequence, Union
from alembic import op

revision: str = "d4e9b2c3f5a7"
down_revision: Union[str, Sequence[str], None] = "c3d8a1b2e4f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("DROP POLICY IF EXISTS cameras_tenant_isolation ON cameras;")
    op.execute("""
        CREATE POLICY cameras_tenant_isolation ON cameras
        FOR ALL
        USING (
            current_setting('app.access_mode', true) IS DISTINCT FROM 'delegated'
            AND tenant_id = current_setting('app.current_tenant', true)::uuid
        )
        WITH CHECK (
            current_setting('app.access_mode', true) IS DISTINCT FROM 'delegated'
            AND tenant_id = current_setting('app.current_tenant', true)::uuid
        );
    """)
    op.execute("""
        CREATE POLICY cameras_delegated_read ON cameras
        FOR SELECT
        USING (
            current_setting('app.access_mode', true) = 'delegated'
            AND tenant_id = current_setting('app.delegated_tenant', true)::uuid
            AND EXISTS (
                SELECT 1 FROM access_delegations
                WHERE parent_user_id = current_setting('app.current_user', true)::uuid
                  AND child_tenant_id = tenant_id
                  AND expires_at > now()
            )
        );
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS cameras_delegated_read ON cameras;")
    op.execute("DROP POLICY IF EXISTS cameras_tenant_isolation ON cameras;")
    op.execute("""
        CREATE POLICY cameras_tenant_isolation ON cameras
        FOR ALL
        USING (tenant_id = current_setting('app.current_tenant', true)::uuid)
        WITH CHECK (tenant_id = current_setting('app.current_tenant', true)::uuid);
    """)
