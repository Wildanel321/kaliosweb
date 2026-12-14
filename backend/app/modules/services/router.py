from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import settings
from app.core.helper_client import HelperError
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import AuthenticatedUser, get_current_user, require_role
from app.modules.services.service import get_helper_client, list_systemd_units, validate_unit

router = APIRouter(prefix="/services", tags=["services"])


@router.get("")
async def get_services(
    search: str | None = Query(default=None),
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return list_systemd_units(search=search)


@router.get("/{unit}/logs")
async def get_service_logs(
    unit: str,
    lines: int = Query(default=60, ge=10, le=200),
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    try:
        valid_unit = validate_unit(unit, allow_protected=True)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    client = get_helper_client()
    try:
        res = await client.call("systemd.journal", {"unit": valid_unit, "lines": lines})
    except HelperError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return {"unit": valid_unit, "logs": res.get("stdout", "")}


@router.post("/{unit}/{op}")
async def control_service(
    unit: str,
    op: Literal["start", "stop", "restart", "enable", "disable"],
    admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    try:
        valid_unit = validate_unit(unit, allow_protected=False)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    client = get_helper_client()
    try:
        res = await client.call("systemd.action", {"op": op, "unit": valid_unit})
    except HelperError as exc:
        record_audit(
            settings.resolved_db_path(),
            module="services",
            action=op,
            status="failure",
            user_id=admin.id,
            username=admin.username,
            target=valid_unit,
            ip_address=admin.ip_address,
            details=str(exc),
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    ok = res.get("returncode") == 0
    record_audit(
        settings.resolved_db_path(),
        module="services",
        action=op,
        status="success" if ok else "failure",
        user_id=admin.id,
        username=admin.username,
        target=valid_unit,
        ip_address=admin.ip_address,
    )
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=res.get("stderr") or f"systemctl {op} failed.",
        )
    return {"unit": valid_unit, "op": op, "status": "ok"}
