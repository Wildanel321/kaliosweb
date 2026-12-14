from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from app.core.config import settings
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import AuthenticatedUser, get_current_user, require_role
from app.modules.network.service import get_network_overview, run_diagnostic

router = APIRouter(prefix="/network", tags=["network"])


class DiagnosticRequest(BaseModel):
    tool: Literal["ping", "tracepath", "tcp_check"]
    target: str = Field(min_length=1, max_length=253)
    port: int | None = Field(default=None, ge=1, le=65535)
    count: int = Field(default=4, ge=1, le=6)


@router.get("/overview")
async def network_overview(_: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return get_network_overview()


@router.post("/diagnostics")
async def network_diagnostics(
    payload: DiagnosticRequest,
    user: AuthenticatedUser = Depends(require_role("admin", "operator")),
) -> dict:
    try:
        res = await run_diagnostic(
            tool=payload.tool,
            target=payload.target,
            port=payload.port,
            count=payload.count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    record_audit(
        settings.resolved_db_path(),
        module="network",
        action=f"diag_{payload.tool}",
        status="success" if res.get("returncode") == 0 else "failure",
        user_id=user.id,
        username=user.username,
        target=payload.target,
        ip_address=user.ip_address,
    )
    return res
