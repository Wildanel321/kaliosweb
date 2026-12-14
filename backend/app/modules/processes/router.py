from __future__ import annotations

from typing import Literal

import psutil
from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.core.config import settings
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import AuthenticatedUser, get_current_user, require_role
from app.modules.processes.service import ProtectedProcessError, list_processes, signal_process

router = APIRouter(prefix="/processes", tags=["processes"])


class SignalRequest(BaseModel):
    signal: Literal["TERM", "KILL"] = "TERM"


@router.get("")
async def get_processes(
    search: str | None = Query(default=None),
    sort_by: Literal["cpu", "memory", "pid"] = Query(default="cpu"),
    limit: int = Query(default=150, ge=10, le=300),
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return list_processes(search=search, sort_by=sort_by, limit=limit)


@router.post("/{pid}/signal")
async def send_process_signal(
    pid: int,
    payload: SignalRequest,
    user: AuthenticatedUser = Depends(require_role("admin", "operator")),
) -> dict:
    try:
        res = signal_process(pid, payload.signal)
    except ProtectedProcessError as exc:
        record_audit(
            settings.resolved_db_path(),
            module="processes",
            action=f"signal_{payload.signal}",
            status="denied",
            user_id=user.id,
            username=user.username,
            target=str(pid),
            ip_address=user.ip_address,
            details=str(exc),
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except psutil.NoSuchProcess as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"PID {pid} not found.") from exc
    except psutil.AccessDenied as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="OS permission denied for PID.") from exc

    record_audit(
        settings.resolved_db_path(),
        module="processes",
        action=f"signal_{payload.signal}",
        status="success",
        user_id=user.id,
        username=user.username,
        target=f"{pid}:{res['name']}",
        ip_address=user.ip_address,
    )
    return res
