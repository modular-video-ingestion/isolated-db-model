"""nullif empty guCs in rls uuid casts

Revision ID: a7b2e5f6c8d0
Revises: f6a1d4e5b7c9
Create Date: 2026-09-04
"""
from typing import Sequence, Union
from alembic import op

revision: str = "a7b2e5f6c8d0"
down_revision: Union[str, Sequence[str], None] = "f6a1d4e5b7c9"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TENANT = "NULLIF(current_setting('app.current_tenant', true), '')::uuid"
USER = "NULLIF(current_setting('app.current_user', true), '')::uuid"
DELEGATED = "NULLIF(current_setting('app.delegated_tenant', true), '')::uuid"


def upgrade() -> None:
    op.execute("DROP POLICY IF EXISTS cameras_tenant_isolation ON cameras;")
    op.execute("DROP POLICY IF EXISTS cameras_delegated_read ON cameras;")
    op.execute("DROP POLICY IF EXISTS cameras_delegated_write ON cameras;")
    op.execute("DROP POLICY IF EXISTS tenants_self_visibility ON tenants;")
    op.execute("DROP POLICY IF EXISTS delegations_child_isolation ON access_delegations;")
    op.execute("DROP POLICY IF EXISTS audit_actor_or_target ON access_audit_log;")

    op.execute(f"""
        CREATE POLICY cameras_tenant_isolation ON cameras
        FOR ALL
        USING (
            current_setting('app.access_mode', true) IS DISTINCT FROM 'delegated'
            AND tenant_id = {TENANT}
        )
        WITH CHECK (
            current_setting('app.access_mode', true) IS DISTINCT FROM 'delegated'
            AND tenant_id = {TENANT}
        );
    """)
    op.execute(f"""
        CREATE POLICY cameras_delegated_read ON cameras
        FOR SELECT
        USING (
            current_setting('app.access_mode', true) = 'delegated'
            AND tenant_id = {DELEGATED}
            AND EXISTS (
                SELECT 1 FROM access_delegations
                WHERE parent_user_id = {USER}
                  AND child_tenant_id = tenant_id
                  AND expires_at > now()
            )
        );
    """)
    op.execute(f"""
        CREATE POLICY cameras_delegated_write ON cameras
        FOR ALL
        USING (
            current_setting('app.access_mode', true) = 'delegated'
            AND tenant_id = {DELEGATED}
            AND EXISTS (
                SELECT 1 FROM access_delegations
                WHERE parent_user_id = {USER}
                  AND child_tenant_id = tenant_id
                  AND expires_at > now()
                  AND permission = 'manage_cameras'
            )
        )
        WITH CHECK (
            current_setting('app.access_mode', true) = 'delegated'
            AND tenant_id = {DELEGATED}
            AND EXISTS (
                SELECT 1 FROM access_delegations
                WHERE parent_user_id = {USER}
                  AND child_tenant_id = tenant_id
                  AND expires_at > now()
                  AND permission = 'manage_cameras'
            )
        );
    """)
    op.execute(f"""
        CREATE POLICY tenants_self_visibility ON tenants
        FOR ALL
        USING (id = {TENANT})
        WITH CHECK (id = {TENANT});
    """)
    op.execute(f"""
        CREATE POLICY delegations_child_isolation ON access_delegations
        FOR ALL
        USING (child_tenant_id = {TENANT})
        WITH CHECK (child_tenant_id = {TENANT});
    """)
    op.execute(f"""
        CREATE POLICY audit_actor_or_target ON access_audit_log
        FOR ALL
        USING (actor_tenant_id = {TENANT} OR target_tenant_id = {TENANT})
        WITH CHECK (actor_tenant_id = {TENANT} OR target_tenant_id = {TENANT});
    """)


def downgrade() -> None:
    pass
