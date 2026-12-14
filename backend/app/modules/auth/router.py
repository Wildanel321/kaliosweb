from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.config import settings
from app.core.database import get_db_connection
from app.core.security import (
    SlidingWindowRateLimiter,
    generate_token,
    hash_password,
    utc_expires_iso,
    utc_now_iso,
    validate_password_strength,
    verify_password,
)
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import (
    AuthenticatedUser,
    extract_client_ip,
    get_current_user,
    get_optional_user,
)
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    SetupRequest,
    UserOut,
)

router = APIRouter(prefix="/auth", tags=["auth"])

login_rate_limiter = SlidingWindowRateLimiter(
    max_attempts=settings.login_rate_limit_attempts,
    window_seconds=settings.login_rate_limit_window_seconds,
)


def _issue_session_cookies(
    response: Response,
    *,
    user_id: int,
    ip_address: str,
    user_agent: str,
) -> str:
    session_id = generate_token(32)
    csrf_token = generate_token(24)
    expires_at = utc_expires_iso(settings.session_ttl_seconds)

    with get_db_connection(settings.resolved_db_path()) as conn:
        conn.execute(
            """
            INSERT INTO sessions (id, user_id, csrf_token, ip_address, user_agent, expires_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (session_id, user_id, csrf_token, ip_address, user_agent[:256], expires_at),
        )
        conn.execute(
            "UPDATE users SET last_login_at = ? WHERE id = ?",
            (utc_now_iso(), user_id),
        )

    response.set_cookie(
        key=settings.session_cookie_name,
        value=session_id,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_seconds,
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        httponly=False,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_seconds,
        path="/",
    )
    return csrf_token


def _clear_session_cookies(response: Response) -> None:
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")


@router.get("/status")
async def auth_status(user: AuthenticatedUser | None = Depends(get_optional_user)) -> dict:
    with get_db_connection(settings.resolved_db_path()) as conn:
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        user_row = None
        if user is not None:
            user_row = conn.execute(
                "SELECT id, username, role, is_active, created_at, last_login_at FROM users WHERE id = ?",
                (user.id,),
            ).fetchone()

    user_out = (
        UserOut(
            id=user_row["id"],
            username=user_row["username"],
            role=user_row["role"],
            is_active=bool(user_row["is_active"]),
            created_at=user_row["created_at"],
            last_login_at=user_row["last_login_at"],
        ).model_dump()
        if user_row
        else None
    )
    return {
        "initialized": user_count > 0,
        "authenticated": user_out is not None,
        "user": user_out,
        "csrf_token": user.csrf_token if user else None,
    }


@router.post("/setup", status_code=status.HTTP_201_CREATED)
async def initial_setup(payload: SetupRequest, request: Request, response: Response) -> dict:
    strength_error = validate_password_strength(payload.password)
    if strength_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=strength_error)

    ip_addr = extract_client_ip(request)
    pw_hash = hash_password(payload.password)

    with get_db_connection(settings.resolved_db_path()) as conn:
        existing = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if existing > 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="System is already initialized.",
            )
        cursor = conn.execute(
            "INSERT INTO users (username, password_hash, role, is_active) VALUES (?, ?, 'admin', 1)",
            (payload.username, pw_hash),
        )
        user_id = int(cursor.lastrowid)

    csrf_token = _issue_session_cookies(
        response,
        user_id=user_id,
        ip_address=ip_addr,
        user_agent=request.headers.get("user-agent", ""),
    )
    record_audit(
        settings.resolved_db_path(),
        module="auth",
        action="initial_setup",
        status="success",
        user_id=user_id,
        username=payload.username,
        target="admin_account",
        ip_address=ip_addr,
        details="Created initial administrator account.",
    )
    return {
        "message": "Administrator account created.",
        "username": payload.username,
        "role": "admin",
        "csrf_token": csrf_token,
    }


@router.post("/login")
async def login(payload: LoginRequest, request: Request, response: Response) -> dict:
    ip_addr = extract_client_ip(request)
    rate_key = f"{ip_addr}:{payload.username.lower()}"

    if login_rate_limiter.is_limited(rate_key):
        record_audit(
            settings.resolved_db_path(),
            module="auth",
            action="login",
            status="denied",
            username=payload.username,
            ip_address=ip_addr,
            details="Rate limit exceeded.",
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again later.",
        )

    with get_db_connection(settings.resolved_db_path()) as conn:
        row = conn.execute(
            "SELECT id, username, password_hash, role, is_active FROM users WHERE username = ?",
            (payload.username,),
        ).fetchone()

    if not row or not row["is_active"] or not verify_password(row["password_hash"], payload.password):
        login_rate_limiter.record_failure(rate_key)
        record_audit(
            settings.resolved_db_path(),
            module="auth",
            action="login",
            status="failure",
            username=payload.username,
            ip_address=ip_addr,
            details="Invalid credentials or inactive account.",
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    login_rate_limiter.clear(rate_key)
    csrf_token = _issue_session_cookies(
        response,
        user_id=row["id"],
        ip_address=ip_addr,
        user_agent=request.headers.get("user-agent", ""),
    )
    record_audit(
        settings.resolved_db_path(),
        module="auth",
        action="login",
        status="success",
        user_id=row["id"],
        username=row["username"],
        ip_address=ip_addr,
        details="Authenticated web session.",
    )
    return {
        "user": {
            "id": row["id"],
            "username": row["username"],
            "role": row["role"],
        },
        "csrf_token": csrf_token,
    }


@router.post("/logout")
async def logout(
    response: Response,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    with get_db_connection(settings.resolved_db_path()) as conn:
        conn.execute("UPDATE sessions SET revoked = 1 WHERE id = ?", (user.session_id,))
    _clear_session_cookies(response)
    record_audit(
        settings.resolved_db_path(),
        module="auth",
        action="logout",
        status="success",
        user_id=user.id,
        username=user.username,
        ip_address=user.ip_address,
    )
    return {"message": "Signed out."}


@router.get("/me")
async def get_me(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    with get_db_connection(settings.resolved_db_path()) as conn:
        row = conn.execute(
            "SELECT id, username, role, is_active, created_at, last_login_at FROM users WHERE id = ?",
            (user.id,),
        ).fetchone()
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return {
        "user": UserOut(
            id=row["id"],
            username=row["username"],
            role=row["role"],
            is_active=bool(row["is_active"]),
            created_at=row["created_at"],
            last_login_at=row["last_login_at"],
        ).model_dump(),
        "csrf_token": user.csrf_token,
    }


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    user: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    strength_error = validate_password_strength(payload.new_password)
    if strength_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=strength_error)

    with get_db_connection(settings.resolved_db_path()) as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE id = ?",
            (user.id,),
        ).fetchone()
        if not row or not verify_password(row["password_hash"], payload.current_password):
            record_audit(
                settings.resolved_db_path(),
                module="auth",
                action="change_password",
                status="failure",
                user_id=user.id,
                username=user.username,
                ip_address=user.ip_address,
                details="Current password mismatch.",
            )
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )

        new_hash = hash_password(payload.new_password)
        conn.execute(
            "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
            (new_hash, utc_now_iso(), user.id),
        )
        conn.execute(
            "UPDATE sessions SET revoked = 1 WHERE user_id = ? AND id != ?",
            (user.id, user.session_id),
        )

    record_audit(
        settings.resolved_db_path(),
        module="auth",
        action="change_password",
        status="success",
        user_id=user.id,
        username=user.username,
        ip_address=user.ip_address,
        details="Password updated and other sessions revoked.",
    )
    return {"message": "Password updated."}
