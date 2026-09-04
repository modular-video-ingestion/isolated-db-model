# Isolated DB Model

Hierarchical multi-tenant isolation layer using PostgreSQL Row-Level Security (RLS), async SQLAlchemy, and FastAPI.

This service is the DB/isolation layer only. There is no users table and no login. User identity (`sub`, `parent_user_id`, `granted_by`) comes from JWTs. In development, org signup mints those tokens.

## What it does

- Two-level tenant hierarchy only: **parent** orgs contain **child** tenants. A parent cannot have a parent.
- Child tenants own cameras. Parent tenants cannot.
- Sibling children cannot see each other's data. RLS enforces this fail-closed.
- JWT auth binds `app.current_tenant` (and related GUCs) per transaction via `set_config(..., true)`.
- Child admins can grant time-limited access to a **parent user**. That user assumes role and gets a short-lived scoped JWT.
- Delegated camera access is permission-scoped (`read_analytics`, `read_streams`, `manage_cameras`).
- Cross-tenant events are written to an append-only audit log.

## Tech stack

- PostgreSQL 16 with RLS (`ENABLE` + `FORCE`)
- SQLAlchemy 2.0 async + asyncpg
- FastAPI + Uvicorn
- PyJWT RS256
- Alembic (async migrations)

The app connects as `app_user` (non-superuser). Alembic uses the admin URL.

## Setup

```bash
docker run --name isolated-db -e POSTGRES_USER=admin -e POSTGRES_PASSWORD=admin123 -e POSTGRES_DB=isolated_db -p 5432:5432 -d postgres:16

pip install -r requirements.txt
cp .env.example .env

alembic upgrade head
uvicorn app.main:app --port 8000
```

`.env`:

```
DATABASE_URL=postgresql+asyncpg://app_user:appuser123@localhost:5432/isolated_db
ALEMBIC_DATABASE_URL=postgresql+asyncpg://admin:admin123@localhost:5432/isolated_db
```

JWT keys default to `keys/private.pem` and `keys/public.pem`.

`GET /health` returns 200 when the DB answers `SELECT 1`.

## There is no login

Tokens are issued at create time only:

- `POST /organizations` returns a parent JWT (24h)
- `POST /organizations/tenants` returns a child JWT (24h)
- `POST /tenants/{child_id}/assume-role` returns a delegated JWT (~15 min)

Creating the org again creates a **new** org. To reuse an existing tenant in dev, mint a token with the same claims signed by `keys/private.pem`.

Parent JWT (dev stand-in: `sub` equals tenant id):

```json
{
  "sub": "<parent-tenant-uuid>",
  "tenant_id": "<parent-tenant-uuid>",
  "tenant_type": "parent",
  "parent_id": null,
  "access_mode": "normal",
  "exp": "<now+24h>"
}
```

Child JWT uses the child id as `sub` / `tenant_id` and sets `parent_id` to the parent tenant.

Send it as `Authorization: Bearer <token>`. Missing/invalid/expired tokens are rejected.

## API

Unauthenticated:

| Method | Path | What |
|---|---|---|
| GET | `/health` | DB ping |
| POST | `/organizations` | Create parent tenant, return JWT |

Authenticated:

| Method | Path | Who | What |
|---|---|---|---|
| POST | `/organizations/tenants` | parent | Create child under this parent, return child JWT |
| GET | `/tenants/me` | any | Current tenant row (RLS-scoped) |
| POST | `/tenants/{child_id}/assume-role` | parent | Scoped JWT if an active grant exists |
| POST | `/cameras` | child, or delegated `manage_cameras` | Create camera. `tenant_id` from JWT, never the body |
| GET | `/cameras` | child or delegated | List cameras |
| GET | `/cameras/{id}` | child or delegated | Get one camera. Other tenant: 404 |
| PATCH | `/cameras/{id}` | child, or delegated `manage_cameras` | Update name/status |
| DELETE | `/cameras/{id}` | child, or delegated `manage_cameras` | Delete |
| POST | `/delegations` | child (not delegated) | Grant access. Body: `parent_user_id`, `permission`, `expires_at` |
| GET | `/delegations` | child (not delegated) | Active grants for this child |
| DELETE | `/delegations/{id}` | child (not delegated) | Revoke |
| GET | `/audit-log` | any | Rows where this tenant is actor or target |

`POST /tenants` (generic create) does not exist. Use the organization endpoints.

## Delegations

A grant is to a **parent user**, not the parent tenant.

- `parent_user_id` must match that user's JWT `sub` at assume-role time
- This layer does not validate that the user exists (no users table)
- `child_tenant_id` and `granted_by` come from the child JWT
- `expires_at` must be in the future
- A garbage `parent_user_id` stores, but assume-role still requires the caller's `sub` to match **and** the caller to be that child's parent tenant

If several active grants exist for the same user+child, assume-role picks the strongest: `manage_cameras` > `read_streams` > `read_analytics`.

The scoped JWT includes `access_mode: "delegated"`, `delegated_tenant`, `original_tenant_id`, and `permission`.

### Permission on cameras

| Permission | GET cameras | `rtsp_url` | POST / PATCH / DELETE |
|---|---|---|---|
| `read_analytics` | yes | omitted | 403 |
| `read_streams` | yes | included | 403 |
| `manage_cameras` | yes | included | allowed |

Delegated tokens cannot create or revoke grants.

## Audit log

Append-only (`INSERT` + `SELECT` for `app_user`, no UPDATE/DELETE). Logged today:

- Delegation create / revoke
- Delegated camera list / read

RLS: visible if `actor_tenant_id` or `target_tenant_id` is the current tenant. Sibling tenants see nothing.

## How RLS works

1. JWT is decoded into `TenantContext`.
2. The DB session starts a transaction and sets (transaction-local):
   - `app.current_tenant`
   - `app.current_user`
   - `app.access_mode`
   - `app.delegated_tenant` when `access_mode` is `delegated`
3. Policies filter rows. Unset/empty GUCs are fail-closed (`NULLIF(..., '')::uuid`).
4. Commit/rollback clears the GUCs (pool-safe).

Cameras: own-tenant policy unless `access_mode` is `delegated`. Delegated SELECT requires an unexpired grant. Delegated writes require `manage_cameras` at both app and RLS.

Org signup and child create use the **admin** session so inserts are not blocked by self-visibility RLS. Assume-role lookups do the same (parent cannot see child rows or grants under RLS).

## Project structure

```
app/
  main.py              FastAPI app + /health
  config.py            Settings from .env
  models.py            Tenant, Camera, AccessDelegation, AccessAuditLog
  schemas.py           Request/response models
  auth.py              JWT encode/decode, TenantContext
  database.py          app_user engine + admin engine, per-request set_config
  audit.py             write_audit helper
  routes/
    organizations.py   signup + create child
    tenants.py         /me + assume-role
    cameras.py         camera CRUD + permission checks
    delegations.py     grant / list / revoke
    audit.py           GET /audit-log
alembic/versions/      schema, roles, RLS
keys/                  RS256 key pair (dev)
```

## Implementation progress

- [x] Project skeleton + async DB connection
- [x] Core schema (tenants + cameras, two-level hierarchy)
- [x] `app_user` role + RLS (fail-closed)
- [x] JWT auth + per-transaction `set_config`
- [x] Camera CRUD with sibling isolation
- [x] Organization onboarding (signup + child JWT)
- [x] Access delegations + assume-role + camera permissions
- [x] Audit log for grants and delegated camera reads
- [ ] Edge ingestion identity (mTLS context)
- [ ] Connection pool safety verification (concurrent leak test)
- [ ] API gateway integration prep (Redis cache, OPA policy, Kafka stubs)
