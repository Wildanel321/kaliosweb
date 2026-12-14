from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.helper_client import HelperError
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import AuthenticatedUser, get_current_user, require_role
from app.modules.packages.service import (
    apt_operation_lock,
    get_helper_client,
    list_installed_packages,
    list_upgradable_packages,
    search_apt_packages,
    validate_package_list,
)

router = APIRouter(prefix="/packages", tags=["packages"])


class PackageBatchRequest(BaseModel):
    packages: list[str] = Field(min_length=1, max_length=25)


@router.get("/installed")
async def get_installed_packages(
    search: str | None = Query(default=None),
    limit: int = Query(default=120, ge=10, le=300),
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return list_installed_packages(search=search, limit=limit)


@router.get("/search")
async def search_packages(
    q: str = Query(..., min_length=1, max_length=64),
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    try:
        return search_apt_packages(q)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/upgradable")
async def get_upgradable(_: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return list_upgradable_packages()


@router.post("/update")
async def apt_update(admin: AuthenticatedUser = Depends(require_role("admin"))) -> dict:
    async with apt_operation_lock:
        client = get_helper_client()
        try:
            res = await client.call("apt.update", {})
        except HelperError as exc:
            record_audit(
                settings.resolved_db_path(),
                module="packages",
                action="update",
                status="failure",
                user_id=admin.id,
                username=admin.username,
                ip_address=admin.ip_address,
                details=str(exc),
            )
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    ok = res.get("returncode") == 0
    record_audit(
        settings.resolved_db_path(),
        module="packages",
        action="update",
        status="success" if ok else "failure",
        user_id=admin.id,
        username=admin.username,
        ip_address=admin.ip_address,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("stderr") or "apt-get update failed.")
    return {"status": "updated", "output": res}


@router.post("/install")
async def apt_install(
    payload: PackageBatchRequest,
    admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    try:
        pkgs = validate_package_list(payload.packages)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    async with apt_operation_lock:
        client = get_helper_client()
        try:
            res = await client.call("apt.install", {"packages": pkgs})
        except HelperError as exc:
            record_audit(
                settings.resolved_db_path(),
                module="packages",
                action="install",
                status="failure",
                user_id=admin.id,
                username=admin.username,
                target=",".join(pkgs),
                ip_address=admin.ip_address,
                details=str(exc),
            )
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    ok = res.get("returncode") == 0
    record_audit(
        settings.resolved_db_path(),
        module="packages",
        action="install",
        status="success" if ok else "failure",
        user_id=admin.id,
        username=admin.username,
        target=",".join(pkgs),
        ip_address=admin.ip_address,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("stderr") or "apt-get install failed.")
    return {"status": "installed", "packages": pkgs, "output": res}


@router.post("/upgrade")
async def apt_upgrade(
    payload: PackageBatchRequest | None = None,
    admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    pkgs: list[str] | None = None
    if payload is not None:
        try:
            pkgs = validate_package_list(payload.packages)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    async with apt_operation_lock:
        client = get_helper_client()
        try:
            res = await client.call("apt.upgrade", {"packages": pkgs} if pkgs else {})
        except HelperError as exc:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    ok = res.get("returncode") == 0
    record_audit(
        settings.resolved_db_path(),
        module="packages",
        action="upgrade",
        status="success" if ok else "failure",
        user_id=admin.id,
        username=admin.username,
        target=",".join(pkgs) if pkgs else "all",
        ip_address=admin.ip_address,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("stderr") or "apt-get upgrade failed.")
    return {"status": "upgraded", "output": res}


@router.post("/remove")
async def apt_remove(
    payload: PackageBatchRequest,
    admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    try:
        pkgs = validate_package_list(payload.packages, forbid_core_removal=True)
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    async with apt_operation_lock:
        client = get_helper_client()
        try:
            res = await client.call("apt.remove", {"packages": pkgs})
        except HelperError as exc:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    ok = res.get("returncode") == 0
    record_audit(
        settings.resolved_db_path(),
        module="packages",
        action="remove",
        status="success" if ok else "failure",
        user_id=admin.id,
        username=admin.username,
        target=",".join(pkgs),
        ip_address=admin.ip_address,
    )
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("stderr") or "apt-get remove failed.")
    return {"status": "removed", "packages": pkgs, "output": res}
