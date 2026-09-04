from typing import AsyncGenerator
from fastapi import Depends
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import text
from app.config import get_settings
from app.auth import get_tenant_context, TenantContext

settings = get_settings()

engine = create_async_engine(settings.DATABASE_URL, pool_pre_ping=True)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

admin_engine = create_async_engine(settings.ALEMBIC_DATABASE_URL, pool_pre_ping=True)
admin_session = async_sessionmaker(admin_engine, class_=AsyncSession, expire_on_commit=False)


async def get_db(
    ctx: TenantContext = Depends(get_tenant_context),
) -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        async with session.begin():
            await session.execute(
                text("SELECT set_config('app.current_tenant', :tid, true)"),
                {"tid": ctx.tenant_id},
            )
            await session.execute(
                text("SELECT set_config('app.current_user', :uid, true)"),
                {"uid": ctx.user_id},
            )
            await session.execute(
                text("SELECT set_config('app.access_mode', :mode, true)"),
                {"mode": ctx.access_mode},
            )
            if ctx.access_mode == "delegated" and ctx.delegated_tenant:
                await session.execute(
                    text("SELECT set_config('app.delegated_tenant', :dt, true)"),
                    {"dt": ctx.delegated_tenant},
                )
            yield session
