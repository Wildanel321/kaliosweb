from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.core.config import settings
from app.modules.audit.service import query_audit_logs
from app.modules.auth.dependencies import AuthenticatedUser, get_current_user

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
async def list_audit_logs(
    module: str | None = Query(default=None),
    status: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    return query_audit_logs(
        settings.resolved_db_path(),
        module=module,
        status=status,
        search=search,
        limit=limit,
        offset=offset,
    )
