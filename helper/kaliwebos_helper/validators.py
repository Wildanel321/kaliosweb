from __future__ import annotations

import ipaddress
import re

PACKAGE_NAME_RE = re.compile(r"^[a-z0-9][a-z0-9+.\-]{0,127}$")
SYSTEMD_UNIT_RE = re.compile(r"^[a-zA-Z0-9@._\-]{1,128}\.(service|socket|timer|target)$")
DOCKER_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.\-]{0,127}$")
HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)*"
    r"[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?$"
)

PROTECTED_UNITS = frozenset({
    "kaliwebos-backend.service",
    "kaliwebos-helper.service",
    "systemd-journald.service",
    "dbus.service",
})


class ValidationError(ValueError):
    """Raised when an input fails strict helper allowlist validation."""


def validate_package_names(packages: list[str]) -> list[str]:
    if not isinstance(packages, list) or not packages or len(packages) > 25:
        raise ValidationError("packages must be a non-empty list of at most 25 items.")
    cleaned: list[str] = []
    for pkg in packages:
        if not isinstance(pkg, str) or not PACKAGE_NAME_RE.match(pkg):
            raise ValidationError(f"Invalid Debian package name: {pkg!r}")
        cleaned.append(pkg)
    return cleaned


def validate_unit_name(unit: str, allow_protected: bool = False) -> str:
    if not isinstance(unit, str) or not SYSTEMD_UNIT_RE.match(unit):
        raise ValidationError(f"Invalid systemd unit name: {unit!r}")
    if not allow_protected and unit in PROTECTED_UNITS:
        raise ValidationError(f"Unit {unit!r} is protected against modification.")
    return unit


def validate_network_target(target: str) -> str:
    if not isinstance(target, str) or not target or target.startswith("-"):
        raise ValidationError(f"Invalid network target: {target!r}")
    try:
        ipaddress.ip_address(target)
        return target
    except ValueError:
        pass
    if HOSTNAME_RE.match(target):
        return target
    raise ValidationError(f"Invalid IP or hostname target: {target!r}")


def validate_docker_ref(ref: str) -> str:
    if not isinstance(ref, str) or not DOCKER_ID_RE.match(ref):
        raise ValidationError(f"Invalid Docker container or image identifier: {ref!r}")
    return ref
