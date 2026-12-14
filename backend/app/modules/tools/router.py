from __future__ import annotations

import re
from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import settings
from app.core.helper_client import HelperError
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import AuthenticatedUser, get_current_user, require_role
from app.modules.tools.service import get_helper_client, is_known_tool_package, list_tools

router = APIRouter(prefix="/tools", tags=["tools"])
PKG_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]{0,127}$")


def _validate_tool_pkg(package_name: str) -> str:
    if not PKG_RE.match(package_name) or not is_known_tool_package(package_name):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown or invalid Kali tool package: {package_name}",
        )
    return package_name


@router.get("")
async def get_tools(
    category: str | None = Query(default=None),
    search: str | None = Query(default=None),
    installed: bool | None = Query(default=None),
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return list_tools(category=category, search=search, installed_only=installed)


@router.post("/{package_name}/install")
async def install_tool(
    package_name: str,
    admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    pkg = _validate_tool_pkg(package_name)
    client = get_helper_client()
    try:
        result = await client.call("apt.install", {"packages": [pkg]})
    except HelperError as exc:
        record_audit(
            settings.resolved_db_path(),
            module="tools",
            action="install",
            status="failure",
            user_id=admin.id,
            username=admin.username,
            target=pkg,
            ip_address=admin.ip_address,
            details=str(exc),
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    ok = result.get("returncode") == 0
    record_audit(
        settings.resolved_db_path(),
        module="tools",
        action="install",
        status="success" if ok else "failure",
        user_id=admin.id,
        username=admin.username,
        target=pkg,
        ip_address=admin.ip_address,
        details=f"returncode={result.get('returncode')}",
    )
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("stderr") or "APT install failed.",
        )
    return {"package": pkg, "status": "installed", "output": result}


@router.post("/{package_name}/remove")
async def remove_tool(
    package_name: str,
    admin: AuthenticatedUser = Depends(require_role("admin")),
) -> dict:
    pkg = _validate_tool_pkg(package_name)
    client = get_helper_client()
    try:
        result = await client.call("apt.remove", {"packages": [pkg]})
    except HelperError as exc:
        record_audit(
            settings.resolved_db_path(),
            module="tools",
            action="remove",
            status="failure",
            user_id=admin.id,
            username=admin.username,
            target=pkg,
            ip_address=admin.ip_address,
            details=str(exc),
        )
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    ok = result.get("returncode") == 0
    record_audit(
        settings.resolved_db_path(),
        module="tools",
        action="remove",
        status="success" if ok else "failure",
        user_id=admin.id,
        username=admin.username,
        target=pkg,
        ip_address=admin.ip_address,
        details=f"returncode={result.get('returncode')}",
    )
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=result.get("stderr") or "APT remove failed.",
        )
    return {"package": pkg, "status": "removed", "output": result}
