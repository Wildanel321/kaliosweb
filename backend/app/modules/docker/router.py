from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import settings
from app.core.helper_client import HelperError
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import AuthenticatedUser, get_current_user, require_role
from app.modules.docker.service import get_docker_overview, get_helper_client, validate_docker_ref
from app.modules.settings.schemas import RuntimeSettingsUpdate
from app.modules.settings.service import get_runtime_settings, save_runtime_settings

router = APIRouter(prefix="/docker", tags=["docker"])


def _require_docker_enabled() -> None:
    cfg = get_runtime_settings(settings.resolved_db_path())
    if not cfg.docker_enabled:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Docker Labs is disabled by default. Enable it first.",
        )


@router.get("/status")
async def docker_status(_: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return await get_docker_overview()


@router.post("/engine/{op}")
async def control_docker_engine(
    op: Literal["start", "stop"],
    admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    cfg = get_runtime_settings(settings.resolved_db_path())
    updated_cfg = RuntimeSettingsUpdate(
        **{**cfg.model_dump(), "docker_enabled": (op == "start")}
    )
    save_runtime_settings(settings.resolved_db_path(), updated_cfg)

    client = get_helper_client()
    try:
        res = await client.call("docker.action", {"op": f"engine_{op}"})
    except HelperError as exc:
        record_audit(
            settings.resolved_db_path(),
            module="docker",
            action=f"engine_{op}",
            status="failure",
            user_id=admin.id,
            username=admin.username,
            ip_address=admin.ip_address,
            details=str(exc),
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    record_audit(
        settings.resolved_db_path(),
        module="docker",
        action=f"engine_{op}",
        status="success" if res.get("returncode") == 0 else "failure",
        user_id=admin.id,
        username=admin.username,
        ip_address=admin.ip_address,
    )
    return {"engine": op, "returncode": res.get("returncode"), "stderr": res.get("stderr", "")}


@router.post("/containers/{target}/{op}")
async def container_action(
    target: str,
    op: Literal["start", "stop", "restart", "rm"],
    user: AuthenticatedUser = Depends(require_role("admin", "operator")),
) -> dict:
    _require_docker_enabled()
    try:
        valid_ref = validate_docker_ref(target)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    client = get_helper_client()
    try:
        res = await client.call("docker.action", {"op": op, "target": valid_ref})
    except HelperError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    ok = res.get("returncode") == 0
    record_audit(
        settings.resolved_db_path(),
        module="docker",
        action=f"container_{op}",
        status="success" if ok else "failure",
        user_id=user.id,
        username=user.username,
        target=valid_ref,
        ip_address=user.ip_address,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("stderr") or f"docker {op} failed.")
    return {"target": valid_ref, "op": op, "status": "ok"}


@router.get("/containers/{target}/logs")
async def container_logs(
    target: str,
    lines: int = Query(default=100, ge=10, le=300),
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    _require_docker_enabled()
    try:
        valid_ref = validate_docker_ref(target)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    client = get_helper_client()
    try:
        res = await client.call("docker.action", {"op": "logs", "target": valid_ref, "lines": lines})
    except HelperError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return {"target": valid_ref, "logs": (res.get("stdout") or "") + (res.get("stderr") or "")}
