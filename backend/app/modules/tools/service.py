from __future__ import annotations

import shutil
import subprocess
from typing import Any

from app.core.config import settings
from app.core.helper_client import HelperClient
from app.modules.tools.catalog import CATALOG_BY_PACKAGE, KALI_TOOLS_CATALOG


def _query_dpkg_statuses(packages: list[str]) -> tuple[bool, dict[str, tuple[bool, str | None]]]:
    dpkg_bin = shutil.which("dpkg-query")
    if dpkg_bin is None:
        return False, {}

    proc = subprocess.run(
        [dpkg_bin, "-W", "-f=${Package}\t${db:Status-Abbrev}\t${Version}\n", *packages],
        capture_output=True,
        text=True,
        timeout=10,
        shell=False,
    )
    statuses: dict[str, tuple[bool, str | None]] = {}
    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) >= 3:
            pkg, abbrev, ver = parts[0].strip(), parts[1].strip(), parts[2].strip()
            installed = abbrev.startswith("ii")
            statuses[pkg] = (installed, ver if installed else None)
    return True, statuses


def list_tools(
    *,
    category: str | None = None,
    search: str | None = None,
    installed_only: bool | None = None,
) -> dict[str, Any]:
    package_names = [t.package for t in KALI_TOOLS_CATALOG]
    apt_available, dpkg_map = _query_dpkg_statuses(package_names)
    categories = sorted({t.category for t in KALI_TOOLS_CATALOG})

    items: list[dict[str, Any]] = []
    q = search.strip().lower() if search else ""

    for spec in KALI_TOOLS_CATALOG:
        if category and spec.category != category:
            continue
        if q and q not in spec.name.lower() and q not in spec.package.lower() and q not in spec.summary.lower():
            continue

        if spec.package in dpkg_map:
            installed, version = dpkg_map[spec.package]
        else:
            binary_found = shutil.which(spec.binary) is not None and not spec.metapackage
            installed = binary_found
            version = None

        if installed_only is True and not installed:
            continue
        if installed_only is False and installed:
            continue

        items.append({
            "package": spec.package,
            "binary": spec.binary,
            "name": spec.name,
            "category": spec.category,
            "summary": spec.summary,
            "metapackage": spec.metapackage,
            "installed": installed,
            "version": version,
        })

    return {
        "apt_available": apt_available,
        "categories": categories,
        "items": items,
    }


def get_helper_client() -> HelperClient:
    return HelperClient(settings.helper_socket, timeout_seconds=600.0)


def is_known_tool_package(package: str) -> bool:
    return package in CATALOG_BY_PACKAGE
