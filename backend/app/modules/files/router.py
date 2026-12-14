from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.core.config import settings
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import AuthenticatedUser, get_current_user, require_role
from app.modules.files.service import (
    PathAccessError,
    UploadLimitError,
    create_directory,
    delete_entry,
    list_directory,
    list_roots,
    read_text_preview,
    rename_entry,
    resolve_safe_path,
    save_upload,
)

router = APIRouter(prefix="/files", tags=["files"])


class MkdirRequest(BaseModel):
    parent: str = Field(min_length=1)
    name: str = Field(min_length=1, max_length=255)


class RenameRequest(BaseModel):
    path: str = Field(min_length=1)
    new_name: str = Field(min_length=1, max_length=255)


def _translate_fs_error(exc: Exception) -> HTTPException:
    if isinstance(exc, PathAccessError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, UploadLimitError):
        return HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail=str(exc))
    if isinstance(exc, FileNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, FileExistsError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, (NotADirectoryError, ValueError)):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="OS permission denied.")
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc))


@router.get("/roots")
async def get_roots(_: AuthenticatedUser = Depends(get_current_user)) -> dict:
    return {"items": list_roots()}


@router.get("/list")
async def browse_directory(
    path: str = Query(..., min_length=1),
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    try:
        return list_directory(path)
    except Exception as exc:
        raise _translate_fs_error(exc) from exc


@router.get("/preview")
async def preview_file(
    path: str = Query(..., min_length=1),
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    try:
        return read_text_preview(path)
    except Exception as exc:
        raise _translate_fs_error(exc) from exc


@router.get("/download")
async def download_file(
    path: str = Query(..., min_length=1),
    user: AuthenticatedUser = Depends(get_current_user),
):
    try:
        target = resolve_safe_path(path)
        if not target.is_file():
            raise FileNotFoundError("File not found.")
    except Exception as exc:
        raise _translate_fs_error(exc) from exc

    record_audit(
        settings.resolved_db_path(),
        module="files",
        action="download",
        status="success",
        user_id=user.id,
        username=user.username,
        target=str(target),
        ip_address=user.ip_address,
    )
    return FileResponse(path=str(target), filename=target.name, media_type="application/octet-stream")


@router.post("/mkdir", status_code=status.HTTP_201_CREATED)
async def mkdir_endpoint(
    payload: MkdirRequest,
    user: AuthenticatedUser = Depends(require_role("admin", "operator")),
) -> dict:
    try:
        res = create_directory(payload.parent, payload.name)
    except Exception as exc:
        raise _translate_fs_error(exc) from exc

    record_audit(
        settings.resolved_db_path(),
        module="files",
        action="mkdir",
        status="success",
        user_id=user.id,
        username=user.username,
        target=res["path"],
        ip_address=user.ip_address,
    )
    return res


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_file_endpoint(
    path: str = Form(...),
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(require_role("admin", "operator")),
) -> dict:
    try:
        res = await save_upload(path, file)
    except Exception as exc:
        raise _translate_fs_error(exc) from exc

    record_audit(
        settings.resolved_db_path(),
        module="files",
        action="upload",
        status="success",
        user_id=user.id,
        username=user.username,
        target=res["path"],
        ip_address=user.ip_address,
        details=f"size={res['size_bytes']}",
    )
    return res


@router.post("/rename")
async def rename_endpoint(
    payload: RenameRequest,
    user: AuthenticatedUser = Depends(require_role("admin", "operator")),
) -> dict:
    try:
        res = rename_entry(payload.path, payload.new_name)
    except Exception as exc:
        raise _translate_fs_error(exc) from exc

    record_audit(
        settings.resolved_db_path(),
        module="files",
        action="rename",
        status="success",
        user_id=user.id,
        username=user.username,
        target=res["new_path"],
        ip_address=user.ip_address,
        details=f"from={res['old_path']}",
    )
    return res


@router.delete("")
async def delete_endpoint(
    path: str = Query(..., min_length=1),
    user: AuthenticatedUser = Depends(require_role("admin", "operator")),
) -> dict:
    try:
        res = delete_entry(path)
    except Exception as exc:
        raise _translate_fs_error(exc) from exc

    record_audit(
        settings.resolved_db_path(),
        module="files",
        action="delete",
        status="success",
        user_id=user.id,
        username=user.username,
        target=res["deleted"],
        ip_address=user.ip_address,
    )
    return res
