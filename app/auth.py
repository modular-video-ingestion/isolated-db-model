import contextvars
from dataclasses import dataclass
from typing import Optional
from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
from app.config import get_settings

security = HTTPBearer()

settings = get_settings()
_public_key = open(settings.JWT_PUBLIC_KEY_PATH).read()
_private_key = open(settings.JWT_PRIVATE_KEY_PATH).read()


@dataclass
class TenantContext:
    tenant_id: str
    tenant_type: str
    user_id: str
    parent_id: Optional[str]
    access_mode: str
    delegated_tenant: Optional[str] = None
    permission: Optional[str] = None


tenant_ctx: contextvars.ContextVar[Optional[TenantContext]] = contextvars.ContextVar(
    "tenant_ctx", default=None
)


def decode_jwt(token: str) -> dict:
    try:
        return jwt.decode(token, _public_key, algorithms=["RS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


def create_jwt(payload: dict) -> str:
    return jwt.encode(payload, _private_key, algorithm="RS256")


async def get_tenant_context(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> TenantContext:
    claims = decode_jwt(credentials.credentials)
    ctx = TenantContext(
        tenant_id=claims["tenant_id"],
        tenant_type=claims["tenant_type"],
        user_id=claims["sub"],
        parent_id=claims.get("parent_id"),
        access_mode=claims.get("access_mode", "normal"),
        delegated_tenant=claims.get("delegated_tenant"),
        permission=claims.get("permission"),
    )
    tenant_ctx.set(ctx)
    return ctx
