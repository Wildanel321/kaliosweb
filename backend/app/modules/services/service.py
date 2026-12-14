from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess
from typing import Any

from app.core.config import settings
from app.core.helper_client import HelperClient

UNIT_RE = re.compile(r"^[a-zA-Z0-9@._\-]{1,128}\.(service|socket|timer|target)$")
PROTECTED_UNITS = frozenset({
    "kaliwebos-backend.service",
    "kaliwebos-helper.service",
    "systemd-journald.service",
    "dbus.service",
})


def is_systemd_running() -> bool:
    return shutil.which("systemctl") is not None and Path("/run/systemd/system").exists()


def list_systemd_units(search: str | None = None) -> dict[str, Any]:
    if not is_systemd_running():
        return {"systemd_available": False, "items": []}

    proc = subprocess.run(
        ["systemctl", "list-units", "--type=service", "--all", "--no-pager", "--output=json"],
        capture_output=True,
        text=True,
        timeout=15,
        shell=False,
    )
    if proc.returncode != 0:
        return {"systemd_available": False, "items": [], "error": proc.stderr.strip()}

    try:
        raw_units = json.loads(proc.stdout)
    except json.JSONDecodeError:
        raw_units = []

    q = search.strip().lower() if search else ""
    items: list[dict[str, Any]] = []
    for unit in raw_units:
        name = unit.get("unit", "")
        desc = unit.get("description", "")
        if q and q not in name.lower() and q not in desc.lower():
            continue
        items.append({
            "unit": name,
            "load": unit.get("load", ""),
            "active": unit.get("active", ""),
            "sub": unit.get("sub", ""),
            "description": desc,
            "protected": name in PROTECTED_UNITS,
        })

    return {"systemd_available": True, "items": items}


def get_helper_client() -> HelperClient:
    return HelperClient(settings.helper_socket, timeout_seconds=60.0)


def validate_unit(unit: str, *, allow_protected: bool = False) -> str:
    if not UNIT_RE.match(unit):
        raise ValueError(f"Invalid systemd unit name: {unit}")
    if not allow_protected and unit in PROTECTED_UNITS:
        raise PermissionError(f"Unit {unit} is protected.")
    return unit
