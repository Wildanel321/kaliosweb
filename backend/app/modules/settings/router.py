from __future__ import annotations

import sqlite3
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.config import settings
from app.core.database import get_db_connection
from app.core.security import hash_password, utc_now_iso, validate_password_strength
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import AuthenticatedUser, get_current_user, require_role
from app.modules.auth.schemas import UserOut
from app.modules.settings.schemas import (
    CreateUserRequest,
    RuntimeSettingsOut,
    RuntimeSettingsUpdate,
    UpdateUserRequest,
)
from app.modules.settings.service import get_runtime_settings, save_runtime_settings

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("", response_model=RuntimeSettingsOut)
async def read_settings(_: AuthenticatedUser = Depends(get_current_user)) -> RuntimeSettingsOut:
    return get_runtime_settings(settings.resolved_db_path())


@router.put("", response_model=RuntimeSettingsOut)
async def update_settings(
    payload: RuntimeSettingsUpdate,
    user: AuthenticatedUser = Depends(require_role("admin")),
) -> RuntimeSettingsOut:
    updated = save_runtime_settings(settings.resolved_db_path(), payload)
    record_audit(
        settings.resolved_db_path(),
        module="settings",
        action="update_runtime_settings",
        status="success",
        user_id=user.id,
        username=user.username,
        target="runtime_policy",
        ip_address=user.ip_address,
    )
    return updated


@router.get("/users")
async def list_users(
    _: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    with get_db_connection(settings.resolved_db_path()) as conn:
        rows = conn.execute(
            "SELECT id, username, role, is_active, created_at, last_login_at FROM users ORDER BY id ASC"
        ).fetchall()
    return {
        "items": [
            UserOut(
                id=r["id"],
                username=r["username"],
                role=r["role"],
                is_active=bool(r["is_active"]),
                created_at=r["created_at"],
                last_login_at=r["last_login_at"],
            ).model_dump()
            for r in rows
        ]
    }


@router.post("/users", status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: CreateUserRequest,
    admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    strength_error = validate_password_strength(payload.password)
    if strength_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=strength_error)

    pw_hash = hash_password(payload.password)
    try:
        with get_db_connection(settings.resolved_db_path()) as conn:
            cursor = conn.execute(
                "INSERT INTO users (username, password_hash, role, is_active) VALUES (?, ?, ?, 1)",
                (payload.username, pw_hash, payload.role),
            )
            new_id = int(cursor.lastrowid)
    except sqlite3.IntegrityError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{payload.username}' already exists.",
        )

    record_audit(
        settings.resolved_db_path(),
        module="settings",
        action="create_user",
        status="success",
        user_id=admin.id,
        username=admin.username,
        target=payload.username,
        ip_address=admin.ip_address,
        details=f"Role={payload.role}",
    )
    return {"id": new_id, "username": payload.username, "role": payload.role}


@router.patch("/users/{user_id}")
async def update_user(
    user_id: int,
    payload: UpdateUserRequest,
    admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    if payload.password is not None:
        strength_error = validate_password_strength(payload.password)
        if strength_error:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=strength_error)

    with get_db_connection(settings.resolved_db_path()) as conn:
        target_row = conn.execute(
            "SELECT id, username, role, is_active FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not target_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        new_role = payload.role if payload.role is not None else target_row["role"]
        new_active = payload.is_active if payload.is_active is not None else bool(target_row["is_active"])

        if target_row["role"] == "admin" and (new_role != "admin" or not new_active):
            other_admins = conn.execute(
                "SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1 AND id != ?",
                (user_id,),
            ).fetchone()[0]
            if other_admins == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot demote or disable the last active administrator.",
                )

        if payload.password is not None:
            conn.execute(
                "UPDATE users SET role = ?, is_active = ?, password_hash = ?, updated_at = ? WHERE id = ?",
                (new_role, int(new_active), hash_password(payload.password), utc_now_iso(), user_id),
            )
            conn.execute("UPDATE sessions SET revoked = 1 WHERE user_id = ?", (user_id,))
        else:
            conn.execute(
                "UPDATE users SET role = ?, is_active = ?, updated_at = ? WHERE id = ?",
                (new_role, int(new_active), utc_now_iso(), user_id),
            )
            if not new_active:
                conn.execute("UPDATE sessions SET revoked = 1 WHERE user_id = ?", (user_id,))

    record_audit(
        settings.resolved_db_path(),
        module="settings",
        action="update_user",
        status="success",
        user_id=admin.id,
        username=admin.username,
        target=target_row["username"],
        ip_address=admin.ip_address,
        details=f"role={new_role}, active={new_active}",
    )
    return {"id": user_id, "username": target_row["username"], "role": new_role, "is_active": new_active}


@router.delete("/users/{user_id}")
async def delete_user(
    user_id: int,
    admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own active account.",
        )

    with get_db_connection(settings.resolved_db_path()) as conn:
        target_row = conn.execute(
            "SELECT id, username, role, is_active FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
        if not target_row:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

        if target_row["role"] == "admin" and target_row["is_active"]:
            other_admins = conn.execute(
                "SELECT COUNT(*) FROM users WHERE role = 'admin' AND is_active = 1 AND id != ?",
                (user_id,),
            ).fetchone()[0]
            if other_admins == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot delete the last active administrator.",
                )

        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))

    record_audit(
        settings.resolved_db_path(),
        module="settings",
        action="delete_user",
        status="success",
        user_id=admin.id,
        username=admin.username,
        target=target_row["username"],
        ip_address=admin.ip_address,
    )
    return {"deleted": user_id}
