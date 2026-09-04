"""add delegated camera write RLS for manage_cameras

Revision ID: f6a1d4e5b7c9
Revises: e5f0c3d4a6b8
Create Date: 2026-09-04
"""
from typing import Sequence, Union
from alembic import op

revision: str = "f6a1d4e5b7c9"
down_revision: Union[str, Sequence[str], None] = "e5f0c3d4a6b8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        CREATE POLICY cameras_delegated_write ON cameras
        FOR ALL
        USING (
            current_setting('app.access_mode', true) = 'delegated'
            AND tenant_id = current_setting('app.delegated_tenant', true)::uuid
            AND EXISTS (
                SELECT 1 FROM access_delegations
                WHERE parent_user_id = current_setting('app.current_user', true)::uuid
                  AND child_tenant_id = tenant_id
                  AND expires_at > now()
                  AND permission = 'manage_cameras'
            )
        )
        WITH CHECK (
            current_setting('app.access_mode', true) = 'delegated'
            AND tenant_id = current_setting('app.delegated_tenant', true)::uuid
            AND EXISTS (
                SELECT 1 FROM access_delegations
                WHERE parent_user_id = current_setting('app.current_user', true)::uuid
                  AND child_tenant_id = tenant_id
                  AND expires_at > now()
                  AND permission = 'manage_cameras'
            )
        );
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS cameras_delegated_write ON cameras;")
