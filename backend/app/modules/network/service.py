from __future__ import annotations

import ipaddress
import json
from pathlib import Path
import re
import shutil
import socket
import subprocess
from typing import Any

import psutil

from app.core.config import settings
from app.core.helper_client import HelperClient, HelperError

HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)*"
    r"[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?$"
)


def validate_target(target: str) -> str:
    cleaned = target.strip()
    if not cleaned or cleaned.startswith("-"):
        raise ValueError("Invalid target address or hostname.")
    try:
        ipaddress.ip_address(cleaned)
        return cleaned
    except ValueError:
        pass
    if HOSTNAME_RE.match(cleaned):
        return cleaned
    raise ValueError("Target must be a valid IPv4/IPv6 address or hostname.")


def _read_routes() -> list[dict[str, Any]]:
    ip_bin = shutil.which("ip")
    if ip_bin:
        try:
            proc = subprocess.run(
                [ip_bin, "-j", "route"],
                capture_output=True,
                text=True,
                timeout=5,
                shell=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                raw = json.loads(proc.stdout)
                return [
                    {
                        "dst": item.get("dst", "default"),
                        "gateway": item.get("gateway", "-"),
                        "dev": item.get("dev", "-"),
                        "protocol": item.get("protocol", "-"),
                        "metric": item.get("metric"),
                    }
                    for item in raw
                ]
        except Exception:
            pass
    return []


def _read_dns() -> dict[str, list[str]]:
    nameservers: list[str] = []
    search_domains: list[str] = []
    resolv = Path("/etc/resolv.conf")
    if resolv.exists():
        try:
            for line in resolv.read_text(encoding="utf-8", errors="ignore").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                parts = stripped.split()
                if parts[0] == "nameserver" and len(parts) >= 2:
                    nameservers.append(parts[1])
                elif parts[0] in {"search", "domain"} and len(parts) >= 2:
                    search_domains.extend(parts[1:])
        except OSError:
            pass
    return {"nameservers": nameservers, "search": search_domains}


def _read_listening_sockets() -> list[dict[str, Any]]:
    listeners: list[dict[str, Any]] = []
    try:
        conns = psutil.net_connections(kind="inet")
    except (psutil.AccessDenied, PermissionError):
        return []

    seen: set[tuple[str, int, str]] = set()
    for conn in conns:
        if conn.status != "LISTEN" or not conn.laddr:
            continue
        proto = "tcp6" if conn.family == socket.AF_INET6 else "tcp"
        key = (conn.laddr.ip, conn.laddr.port, proto)
        if key in seen:
            continue
        seen.add(key)
        listeners.append({
            "proto": proto,
            "address": conn.laddr.ip,
            "port": conn.laddr.port,
            "pid": conn.pid,
        })
    listeners.sort(key=lambda x: (x["port"], x["address"]))
    return listeners[:100]


def get_network_overview() -> dict[str, Any]:
    addrs = psutil.net_if_addrs()
    stats = psutil.net_if_stats()
    io_map = psutil.net_io_counters(pernic=True)

    interfaces: list[dict[str, Any]] = []
    for name, addr_list in addrs.items():
        st = stats.get(name)
        io = io_map.get(name)
        addresses: list[dict[str, str]] = []
        mac = None
        for addr in addr_list:
            fam = str(addr.family)
            if addr.family == socket.AF_INET:
                addresses.append({"family": "IPv4", "address": addr.address, "netmask": addr.netmask or ""})
            elif addr.family == socket.AF_INET6:
                addresses.append({"family": "IPv6", "address": addr.address, "netmask": addr.netmask or ""})
            elif "AF_LINK" in fam or "AF_PACKET" in fam:
                mac = addr.address

        interfaces.append({
            "name": name,
            "is_up": bool(st.isup) if st else False,
            "speed_mbps": st.speed if st else 0,
            "mtu": st.mtu if st else 0,
            "mac": mac,
            "addresses": addresses,
            "bytes_recv": io.bytes_recv if io else 0,
            "bytes_sent": io.bytes_sent if io else 0,
        })

    return {
        "interfaces": interfaces,
        "routes": _read_routes(),
        "dns": _read_dns(),
        "listening_ports": _read_listening_sockets(),
    }


def get_helper_client() -> HelperClient:
    return HelperClient(settings.helper_socket, timeout_seconds=45.0)


async def run_diagnostic(
    *,
    tool: str,
    target: str,
    port: int | None = None,
    count: int = 4,
) -> dict[str, Any]:
    valid_target = validate_target(target)

    if tool == "tcp_check":
        if port is None or port < 1 or port > 65535:
            raise ValueError("Port must be between 1 and 65535 for tcp_check.")
        try:
            with socket.create_connection((valid_target, port), timeout=3.0):
                return {
                    "tool": "tcp_check",
                    "target": valid_target,
                    "port": port,
                    "returncode": 0,
                    "output": f"TCP connection to {valid_target}:{port} succeeded.",
                }
        except OSError as exc:
            return {
                "tool": "tcp_check",
                "target": valid_target,
                "port": port,
                "returncode": 1,
                "output": f"TCP connection to {valid_target}:{port} failed: {exc}",
            }

    if tool in {"ping", "tracepath"}:
        client = get_helper_client()
        try:
            res = await client.call(
                "network.diag",
                {"tool": tool, "target": valid_target, "count": count},
            )
            return {
                "tool": tool,
                "target": valid_target,
                "returncode": res.get("returncode", 1),
                "output": (res.get("stdout") or "") + (res.get("stderr") or ""),
            }
        except HelperError as exc:
            # Fallback to local unprivileged ping/tracepath if helper socket is offline
            binary = shutil.which(tool)
            if not binary:
                raise RuntimeError(str(exc)) from exc
            argv = (
                [binary, "-c", str(max(1, min(count, 6))), valid_target]
                if tool == "ping"
                else [binary, "-n", "-m", "15", valid_target]
            )
            proc = subprocess.run(argv, capture_output=True, text=True, timeout=30, shell=False)
            return {
                "tool": tool,
                "target": valid_target,
                "returncode": proc.returncode,
                "output": (proc.stdout or "") + (proc.stderr or ""),
            }

    raise ValueError(f"Unsupported diagnostic tool: {tool}")
