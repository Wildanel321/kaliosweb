from __future__ import annotations

from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import stat
from typing import Any

from fastapi import UploadFile

from app.core.config import settings
from app.modules.settings.service import get_runtime_settings

MAX_PREVIEW_BYTES = 128 * 1024
UPLOAD_CHUNK_BYTES = 64 * 1024


class PathAccessError(PermissionError):
    """Raised when a requested path escapes configured file roots."""


class UploadLimitError(ValueError):
    """Raised when an uploaded file exceeds max_upload_mb."""


def _resolved_roots() -> list[Path]:
    raw_roots = get_runtime_settings(settings.resolved_db_path()).allowed_file_roots
    return [Path(r).resolve() for r in raw_roots]


def resolve_safe_path(raw_path: str) -> Path:
    if not raw_path or "\x00" in raw_path:
        raise PathAccessError("Invalid path.")
    candidate = Path(raw_path).resolve()
    roots = _resolved_roots()
    for root in roots:
        if candidate == root or candidate.is_relative_to(root):
            return candidate
    raise PathAccessError(f"Access denied outside allowed file roots: {raw_path}")


def is_root_path(path: Path) -> bool:
    resolved = path.resolve()
    return any(resolved == root for root in _resolved_roots())


def validate_single_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned or cleaned in {".", ".."} or "/" in cleaned or "\\" in cleaned or "\x00" in cleaned:
        raise ValueError("Invalid file or directory name.")
    return cleaned


def list_roots() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for root in _resolved_roots():
        items.append({
            "path": str(root),
            "name": root.name or str(root),
            "exists": root.exists() and root.is_dir(),
        })
    return items


def list_directory(raw_path: str) -> dict[str, Any]:
    target = resolve_safe_path(raw_path)
    if not target.exists():
        raise FileNotFoundError(f"Directory not found: {target}")
    if not target.is_dir():
        raise NotADirectoryError(f"Not a directory: {target}")

    entries: list[dict[str, Any]] = []
    with os.scandir(target) as it:
        for entry in it:
            try:
                st = entry.stat(follow_symlinks=False)
                is_dir = stat.S_ISDIR(st.st_mode)
                entries.append({
                    "name": entry.name,
                    "path": str(Path(target) / entry.name),
                    "is_dir": is_dir,
                    "is_symlink": entry.is_symlink(),
                    "size_bytes": 0 if is_dir else st.st_size,
                    "mode": stat.filemode(st.st_mode),
                    "modified_at": datetime.fromtimestamp(st.st_mtime, tz=timezone.utc).isoformat(),
                })
            except OSError:
                continue

    entries.sort(key=lambda item: (not item["is_dir"], item["name"].lower()))
    parent_str: str | None = None
    if not is_root_path(target):
        parent = target.parent
        try:
            resolve_safe_path(str(parent))
            parent_str = str(parent)
        except PathAccessError:
            parent_str = None

    return {
        "path": str(target),
        "parent": parent_str,
        "entries": entries,
    }


def read_text_preview(raw_path: str) -> dict[str, Any]:
    target = resolve_safe_path(raw_path)
    if not target.is_file():
        raise FileNotFoundError("File not found.")
    size = target.stat().st_size
    with target.open("rb") as fh:
        raw = fh.read(MAX_PREVIEW_BYTES + 1)
    truncated = len(raw) > MAX_PREVIEW_BYTES
    sample = raw[:MAX_PREVIEW_BYTES]
    if b"\x00" in sample:
        raise ValueError("Binary file cannot be previewed as text.")
    return {
        "path": str(target),
        "size_bytes": size,
        "truncated": truncated,
        "content": sample.decode("utf-8", errors="replace"),
    }


async def save_upload(raw_dir: str, upload: UploadFile) -> dict[str, Any]:
    target_dir = resolve_safe_path(raw_dir)
    if not target_dir.is_dir():
        raise NotADirectoryError("Destination is not a directory.")

    filename = validate_single_name(Path(upload.filename or "upload.bin").name)
    dest = resolve_safe_path(str(target_dir / filename))

    max_bytes = get_runtime_settings(settings.resolved_db_path()).max_upload_mb * 1024 * 1024
    written = 0
    try:
        with dest.open("wb") as out:
            while True:
                chunk = await upload.read(UPLOAD_CHUNK_BYTES)
                if not chunk:
                    break
                written += len(chunk)
                if written > max_bytes:
                    raise UploadLimitError(f"Upload exceeds limit of {max_bytes // (1024 * 1024)} MB.")
                out.write(chunk)
    except Exception:
        if dest.exists():
            dest.unlink(missing_ok=True)
        raise

    return {"path": str(dest), "name": filename, "size_bytes": written}


def rename_entry(raw_path: str, new_name: str) -> dict[str, str]:
    target = resolve_safe_path(raw_path)
    if is_root_path(target):
        raise PathAccessError("Cannot rename a configured root directory.")
    if not target.exists():
        raise FileNotFoundError("Path not found.")
    safe_name = validate_single_name(new_name)
    destination = resolve_safe_path(str(target.parent / safe_name))
    if destination.exists():
        raise FileExistsError(f"Target already exists: {safe_name}")
    target.rename(destination)
    return {"old_path": str(target), "new_path": str(destination)}


def create_directory(raw_parent: str, name: str) -> dict[str, str]:
    parent = resolve_safe_path(raw_parent)
    if not parent.is_dir():
        raise NotADirectoryError("Parent path is not a directory.")
    safe_name = validate_single_name(name)
    new_dir = resolve_safe_path(str(parent / safe_name))
    new_dir.mkdir(exist_ok=False)
    return {"path": str(new_dir)}


def delete_entry(raw_path: str) -> dict[str, str]:
    target = resolve_safe_path(raw_path)
    if is_root_path(target):
        raise PathAccessError("Cannot delete a configured root directory.")
    if not target.exists() and not target.is_symlink():
        raise FileNotFoundError("Path not found.")
    if target.is_symlink() or target.is_file():
        target.unlink()
    elif target.is_dir():
        shutil.rmtree(target)
    return {"deleted": str(target)}
