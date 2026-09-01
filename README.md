# Isolated DB Model

Hierarchical multi-tenant isolation layer using PostgreSQL Row-Level Security (RLS), async SQLAlchemy, and FastAPI.

## What it does

- Two-level tenant hierarchy: **parent** orgs contain **child** orgs
- Child tenants own cameras; parent tenants cannot
- PostgreSQL RLS enforces data isolation at the database level (fail-closed)
- JWT-based auth extracts tenant context and injects it into each DB transaction
- Sibling tenants are completely invisible to each other

## Tech Stack

- **PostgreSQL 16** with RLS policies
- **SQLAlchemy 2.0** (async with asyncpg)
- **FastAPI** + Uvicorn
- **PyJWT** (RS256 signing)
- **Alembic** (async migrations)

## Setup

```bash
# Start Postgres
docker run --name isolated-db -e POSTGRES_USER=admin -e POSTGRES_PASSWORD=admin123 -e POSTGRES_DB=isolated_db -p 5432:5432 -d postgres:16

# Install deps
pip install -r requirements.txt

# Setup env
cp .env.example .env
# Now edit .env with your actual database credentials

# Run migrations
alembic upgrade head

# Start server
uvicorn app.main:app --port 8000
```

## Project Structure

```
app/
  main.py          # FastAPI app + health endpoint
  config.py        # Settings from .env
  models.py        # Tenant, Camera SQLAlchemy models
  schemas.py       # Pydantic request/response schemas
  auth.py          # JWT decode/encode, TenantContext
  database.py      # Async engine, session with RLS set_config
  routes/
    organizations.py # POST /organizations, POST /organizations/tenants
    tenants.py       # POST /tenants, GET /tenants/me
    cameras.py       # CRUD /cameras
alembic/
  versions/        # Migration files (schema + RLS policies)
keys/
  private.pem      # JWT signing key (dev only)
  public.pem       # JWT verification key
```

## How RLS Works

1. JWT middleware extracts `tenant_id` from the token
2. DB session runs `SET LOCAL app.current_tenant = '<tenant_id>'` inside the transaction
3. PostgreSQL RLS policies filter all queries to only rows matching that tenant
4. When the transaction ends, the session variable is automatically cleared (pool-safe)

## Implementation Progress

- [x] Project skeleton + async DB connection
- [x] Core schema (tenants + cameras with hierarchy constraint)
- [x] Database roles (`app_user`) + RLS policies (fail-closed)
- [x] JWT auth middleware + DB session binding with `set_config`
- [x] CRUD endpoints with end-to-end RLS isolation
- [x] Organization onboarding (signup + child tenant creation with JWT return)
- [ ] Access delegations + assume-role (scoped cross-tenant access)
- [ ] Audit logging (cross-tenant access events)
- [ ] Edge ingestion identity (mTLS context)
- [ ] Connection pool safety verification (concurrent leak test)
- [ ] API gateway integration prep (Redis cache, OPA policy, Kafka stubs)
