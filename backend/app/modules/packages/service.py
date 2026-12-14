from __future__ import annotations

import asyncio
import re
import shutil
import subprocess
from typing import Any

from app.core.config import settings
from app.core.helper_client import HelperClient

PACKAGE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]{0,127}$")
SEARCH_QUERY_RE = re.compile(r"^[a-zA-Z0-9+._\-\s]{1,64}$")

PROTECTED_CORE_PACKAGES = frozenset({
    "apt",
    "base-files",
    "bash",
    "caddy",
    "dpkg",
    "libc6",
    "openssh-server",
    "python3",
    "systemd",
    "systemd-sysv",
})

# Prevent concurrent dpkg/apt lock contention on 2 GB RAM target
apt_operation_lock = asyncio.Lock()


def validate_package_list(packages: list[str], *, forbid_core_removal: bool = False) -> list[str]:
    if not packages or len(packages) > 25:
        raise ValueError("Specify between 1 and 25 package names.")
    cleaned: list[str] = []
    for pkg in packages:
        if not PACKAGE_NAME_RE.match(pkg):
            raise ValueError(f"Invalid package name: {pkg!r}")
        if forbid_core_removal and pkg in PROTECTED_CORE_PACKAGES:
            raise PermissionError(f"Core system package {pkg!r} cannot be removed.")
        cleaned.append(pkg)
    return cleaned


def list_installed_packages(search: str | None = None, limit: int = 120) -> dict[str, Any]:
    dpkg_bin = shutil.which("dpkg-query")
    if not dpkg_bin:
        return {"apt_available": False, "total": 0, "items": []}

    proc = subprocess.run(
        [dpkg_bin, "-W", "-f=${Package}\t${db:Status-Abbrev}\t${Version}\t${binary:Summary}\n"],
        capture_output=True,
        text=True,
        timeout=15,
        shell=False,
    )
    q = search.strip().lower() if search else ""
    items: list[dict[str, str]] = []
    for line in proc.stdout.splitlines():
        parts = line.split("\t", 3)
        if len(parts) < 3 or not parts[1].startswith("ii"):
            continue
        name = parts[0].strip()
        version = parts[2].strip()
        summary = parts[3].strip() if len(parts) > 3 else ""
        if q and q not in name.lower() and q not in summary.lower():
            continue
        items.append({"package": name, "version": version, "summary": summary})

    items.sort(key=lambda x: x["package"])
    return {
        "apt_available": True,
        "total": len(items),
        "items": items[: max(1, min(limit, 300))],
    }


def search_apt_packages(query: str, limit: int = 60) -> dict[str, Any]:
    cleaned = query.strip()
    if not SEARCH_QUERY_RE.match(cleaned):
        raise ValueError("Search query may only contain letters, digits, spaces, +, ., _, and -.")

    apt_cache = shutil.which("apt-cache")
    if not apt_cache:
        return {"apt_available": False, "items": []}

    proc = subprocess.run(
        [apt_cache, "search", "--names-only", cleaned],
        capture_output=True,
        text=True,
        timeout=15,
        shell=False,
    )
    items: list[dict[str, str]] = []
    for line in proc.stdout.splitlines():
        if " - " not in line:
            continue
        pkg, desc = line.split(" - ", 1)
        items.append({"package": pkg.strip(), "summary": desc.strip()})
        if len(items) >= limit:
            break
    return {"apt_available": True, "items": items}


def list_upgradable_packages() -> dict[str, Any]:
    apt_bin = shutil.which("apt")
    if not apt_bin:
        return {"apt_available": False, "items": []}

    proc = subprocess.run(
        [apt_bin, "list", "--upgradable"],
        capture_output=True,
        text=True,
        timeout=20,
        shell=False,
    )
    items: list[dict[str, str]] = []
    for line in proc.stdout.splitlines():
        if "/" not in line or line.startswith("Listing"):
            continue
        name = line.split("/", 1)[0].strip()
        items.append({"package": name, "details": line.strip()})
    return {"apt_available": True, "items": items}


def get_helper_client() -> HelperClient:
    return HelperClient(settings.helper_socket, timeout_seconds=600.0)
