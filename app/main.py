from fastapi import FastAPI
from sqlalchemy import text
from app.database import async_session
from app.routes import tenants, cameras, organizations, delegations, audit

app = FastAPI(title="Isolated DB Model")
app.include_router(organizations.router)
app.include_router(tenants.router)
app.include_router(cameras.router)
app.include_router(delegations.router)
app.include_router(audit.router)


@app.get("/health")
async def health():
    async with async_session() as session:
        result = await session.execute(text("SELECT 1"))
        return {"status": "ok", "db": result.scalar() == 1}
