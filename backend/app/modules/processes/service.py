from __future__ import annotations

import os
from typing import Any, Literal

import psutil


class ProtectedProcessError(PermissionError):
    """Raised when attempting to signal a protected system or control-plane PID."""


def list_processes(
    *,
    search: str | None = None,
    sort_by: Literal["cpu", "memory", "pid"] = "cpu",
    limit: int = 150,
) -> dict[str, Any]:
    q = search.strip().lower() if search else ""
    items: list[dict[str, Any]] = []
    total_count = 0

    for proc in psutil.process_iter(
        ["pid", "name", "username", "status", "cpu_percent", "memory_percent", "memory_info", "cmdline"]
    ):
        try:
            info = proc.info
            total_count += 1
            pid = int(info["pid"])
            name = info.get("name") or ""
            username = info.get("username") or ""
            cmd_list = info.get("cmdline") or []
            cmdline = " ".join(cmd_list) if cmd_list else name

            if q:
                if (
                    q not in name.lower()
                    and q not in cmdline.lower()
                    and q not in username.lower()
                    and q != str(pid)
                ):
                    continue

            mem_info = info.get("memory_info")
            rss_bytes = int(mem_info.rss) if mem_info else 0
            items.append({
                "pid": pid,
                "name": name,
                "username": username,
                "status": info.get("status") or "unknown",
                "cpu_percent": round(float(info.get("cpu_percent") or 0.0), 1),
                "memory_percent": round(float(info.get("memory_percent") or 0.0), 2),
                "rss_bytes": rss_bytes,
                "cmdline": cmdline[:220],
            })
        except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
            continue

    if sort_by == "memory":
        items.sort(key=lambda x: x["rss_bytes"], reverse=True)
    elif sort_by == "pid":
        items.sort(key=lambda x: x["pid"])
    else:
        items.sort(key=lambda x: (x["cpu_percent"], x["rss_bytes"]), reverse=True)

    return {
        "total_processes": total_count,
        "items": items[: max(1, min(limit, 300))],
    }


def signal_process(pid: int, sig: Literal["TERM", "KILL"]) -> dict[str, Any]:
    protected_pids = {0, 1, os.getpid()}
    if hasattr(os, "getppid"):
        protected_pids.add(os.getppid())

    if pid in protected_pids or pid < 2:
        raise ProtectedProcessError(f"PID {pid} is protected and cannot be signaled.")

    proc = psutil.Process(pid)
    proc_name = proc.name()
    if "kaliwebos" in proc_name.lower():
        raise ProtectedProcessError(f"Control-plane process {proc_name} (PID {pid}) is protected.")

    if sig == "TERM":
        proc.terminate()
    else:
        proc.kill()

    return {"pid": pid, "name": proc_name, "signal": sig}
