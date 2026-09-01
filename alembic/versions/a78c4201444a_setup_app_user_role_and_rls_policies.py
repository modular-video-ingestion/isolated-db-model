"""setup app_user role and RLS policies

Revision ID: a78c4201444a
Revises: 4c5f956293fa
Create Date: 2026-09-01
"""
from typing import Sequence, Union
from alembic import op
import os
from urllib.parse import urlparse

revision: str = "a78c4201444a"
down_revision: str = "4c5f956293fa"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_db_url = urlparse(os.environ.get("DATABASE_URL", ""))
APP_USER_PASSWORD = _db_url.password or "changeme"


def upgrade() -> None:
    op.execute(f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_user') THEN
                CREATE ROLE app_user WITH LOGIN PASSWORD '{APP_USER_PASSWORD}';
            END IF;
        END
        $$;
    """)

    op.execute("GRANT USAGE ON SCHEMA public TO app_user;")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON tenants, cameras TO app_user;")

    op.execute("ALTER TABLE cameras ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE cameras FORCE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE tenants FORCE ROW LEVEL SECURITY;")

    op.execute("""
        CREATE POLICY cameras_tenant_isolation ON cameras
        FOR ALL
        USING (tenant_id = current_setting('app.current_tenant', true)::uuid)
        WITH CHECK (tenant_id = current_setting('app.current_tenant', true)::uuid);
    """)

    op.execute("""
        CREATE POLICY tenants_self_visibility ON tenants
        FOR ALL
        USING (id = current_setting('app.current_tenant', true)::uuid)
        WITH CHECK (id = current_setting('app.current_tenant', true)::uuid);
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS cameras_tenant_isolation ON cameras;")
    op.execute("DROP POLICY IF EXISTS tenants_self_visibility ON tenants;")
    op.execute("ALTER TABLE cameras DISABLE ROW LEVEL SECURITY;")
    op.execute("ALTER TABLE tenants DISABLE ROW LEVEL SECURITY;")
    op.execute("REVOKE ALL ON tenants, cameras FROM app_user;")
    op.execute("REVOKE USAGE ON SCHEMA public FROM app_user;")
    op.execute("DROP ROLE IF EXISTS app_user;")
