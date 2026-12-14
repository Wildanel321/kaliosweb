from __future__ import annotations

from dataclasses import dataclass
from typing import Callable
from urllib.parse import urlparse

from fastapi import Depends, HTTPException, Request, WebSocket, status

from app.core.config import settings
from app.core.database import get_db_connection
from app.core.security import constant_time_equals, utc_now_iso
from app.modules.audit.service import record_audit
from app.modules.auth.schemas import RoleType

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


@dataclass(frozen=True)
class AuthenticatedUser:
    id: int
    username: str
    role: RoleType
    session_id: str
    csrf_token: str
    ip_address: str


def extract_client_ip(request: Request) -> str:
    direct_ip = request.client.host if request.client else "unknown"
    if direct_ip in {"127.0.0.1", "::1"}:
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return forwarded[:64]
    return direct_ip[:64]


def _lookup_session(session_token: str, ip_address: str) -> AuthenticatedUser | None:
    if not session_token:
        return None
    now = utc_now_iso()
    with get_db_connection(settings.resolved_db_path()) as conn:
        row = conn.execute(
            """
            SELECT s.id AS session_id, s.csrf_token, s.expires_at, s.revoked,
                   u.id AS user_id, u.username, u.role, u.is_active
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.id = ?
            """,
            (session_token,),
        ).fetchone()
        if not row:
            return None
        if row["revoked"] or not row["is_active"] or row["expires_at"] <= now:
            return None
        return AuthenticatedUser(
            id=row["user_id"],
            username=row["username"],
            role=row["role"],
            session_id=row["session_id"],
            csrf_token=row["csrf_token"],
            ip_address=ip_address,
        )


async def get_optional_user(request: Request) -> AuthenticatedUser | None:
    token = request.cookies.get(settings.session_cookie_name, "")
    return _lookup_session(token, extract_client_ip(request))


async def get_current_user(request: Request) -> AuthenticatedUser:
    ip_addr = extract_client_ip(request)
    token = request.cookies.get(settings.session_cookie_name, "")
    user = _lookup_session(token, ip_addr)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    if request.method.upper() not in SAFE_METHODS:
        csrf_header = request.headers.get("x-csrf-token", "")
        if not csrf_header or not constant_time_equals(csrf_header, user.csrf_token):
            record_audit(
                settings.resolved_db_path(),
                module="auth",
                action="csrf_check",
                status="denied",
                user_id=user.id,
                username=user.username,
                target=request.url.path,
                ip_address=ip_addr,
                details="Missing or invalid CSRF token.",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="CSRF validation failed.",
            )
    return user


def require_role(*roles: RoleType) -> Callable[[Request, AuthenticatedUser], AuthenticatedUser]:
    allowed = frozenset(roles)

    async def dependency(
        request: Request,
        user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if user.role not in allowed:
            record_audit(
                settings.resolved_db_path(),
                module="auth",
                action="rbac_check",
                status="denied",
                user_id=user.id,
                username=user.username,
                target=request.url.path,
                ip_address=user.ip_address,
                details=f"Role {user.role} lacks required roles {sorted(allowed)}.",
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions for this action.",
            )
        return user

    return dependency


async def verify_ws_session(websocket: WebSocket) -> AuthenticatedUser | None:
    origin = websocket.headers.get("origin")
    host = websocket.headers.get("host")
    if origin and host:
        parsed = urlparse(origin)
        if parsed.netloc and parsed.netloc.lower() != host.lower():
            return None

    token = websocket.cookies.get(settings.session_cookie_name, "")
    ip_addr = websocket.client.host if websocket.client else "unknown"
    return _lookup_session(token, ip_addr)
