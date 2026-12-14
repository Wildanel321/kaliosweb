from __future__ import annotations

import json
import re
import shutil
from typing import Any

import psutil

from app.core.config import settings
from app.core.helper_client import HelperClient, HelperError
from app.modules.settings.service import get_runtime_settings

DOCKER_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.\-]{0,127}$")


def validate_docker_ref(target: str) -> str:
    if not DOCKER_ID_RE.match(target):
        raise ValueError(f"Invalid Docker container identifier: {target!r}")
    return target


def get_helper_client() -> HelperClient:
    return HelperClient(settings.helper_socket, timeout_seconds=60.0)


def _parse_json_lines(raw: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for line in raw.splitlines():
        trimmed = line.strip()
        if not trimmed:
            continue
        try:
            items.append(json.loads(trimmed))
        except json.JSONDecodeError:
            continue
    return items


async def get_docker_overview() -> dict[str, Any]:
    runtime_cfg = get_runtime_settings(settings.resolved_db_path())
    docker_installed = shutil.which("docker") is not None
    total_ram_mb = int(psutil.virtual_memory().total / (1024 * 1024))
    memory_warning = (
        f"Host has {total_ram_mb} MB RAM. Keep active containers minimal on 2 GB nodes."
        if total_ram_mb <= 2300
        else None
    )

    if not runtime_cfg.docker_enabled:
        return {
            "enabled": False,
            "docker_installed": docker_installed,
            "daemon_running": False,
            "memory_warning": memory_warning,
            "containers": [],
            "images": [],
        }

    client = get_helper_client()
    try:
        ps_res = await client.call("docker.action", {"op": "ps"})
        if ps_res.get("returncode") != 0:
            return {
                "enabled": True,
                "docker_installed": docker_installed,
                "daemon_running": False,
                "memory_warning": memory_warning,
                "error": ps_res.get("stderr") or "Docker daemon is not running.",
                "containers": [],
                "images": [],
            }
        img_res = await client.call("docker.action", {"op": "images"})
    except HelperError as exc:
        return {
            "enabled": True,
            "docker_installed": docker_installed,
            "daemon_running": False,
            "memory_warning": memory_warning,
            "error": str(exc),
            "containers": [],
            "images": [],
        }

    return {
        "enabled": True,
        "docker_installed": docker_installed,
        "daemon_running": True,
        "memory_warning": memory_warning,
        "containers": _parse_json_lines(ps_res.get("stdout", "")),
        "images": _parse_json_lines(img_res.get("stdout", "")),
    }
