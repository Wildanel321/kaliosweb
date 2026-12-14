from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any, Callable, Dict

try:
    import grp
    import pwd
except ImportError:  # Windows test host
    grp = None  # type: ignore[assignment]
    pwd = None  # type: ignore[assignment]

from kaliwebos_helper.validators import (
    ValidationError,
    validate_docker_ref,
    validate_network_target,
    validate_package_names,
    validate_unit_name,
)

SANITIZED_ENV = {
    "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
    "DEBIAN_FRONTEND": "noninteractive",
    "LC_ALL": "C.UTF-8",
    "LANG": "C.UTF-8",
}

MAX_OUTPUT_BYTES = 512 * 1024


def _run_command(argv: list[str], timeout: int = 300) -> Dict[str, Any]:
    executable = shutil.which(argv[0], path=SANITIZED_ENV["PATH"])
    if executable is None:
        raise RuntimeError(f"Required system binary not found: {argv[0]}")

    proc = subprocess.run(
        [executable, *argv[1:]],
        capture_output=True,
        text=True,
        timeout=timeout,
        shell=False,
        env=SANITIZED_ENV,
    )
    stdout = proc.stdout[:MAX_OUTPUT_BYTES]
    stderr = proc.stderr[:MAX_OUTPUT_BYTES]
    return {
        "returncode": proc.returncode,
        "stdout": stdout,
        "stderr": stderr,
    }


def handle_ping(_: Dict[str, Any]) -> Dict[str, Any]:
    return {"pong": True, "uid": os.getuid() if hasattr(os, "getuid") else -1}


def handle_apt_update(_: Dict[str, Any]) -> Dict[str, Any]:
    return _run_command(["apt-get", "update"], timeout=300)


def handle_apt_install(params: Dict[str, Any]) -> Dict[str, Any]:
    packages = validate_package_names(params.get("packages", []))
    return _run_command(["apt-get", "install", "-y", "--no-install-recommends", *packages], timeout=600)


def handle_apt_remove(params: Dict[str, Any]) -> Dict[str, Any]:
    packages = validate_package_names(params.get("packages", []))
    return _run_command(["apt-get", "remove", "-y", *packages], timeout=300)


def handle_apt_upgrade(params: Dict[str, Any]) -> Dict[str, Any]:
    packages = params.get("packages")
    if packages:
        validated = validate_package_names(packages)
        return _run_command(["apt-get", "install", "-y", "--only-upgrade", *validated], timeout=600)
    return _run_command(["apt-get", "upgrade", "-y"], timeout=600)


def handle_systemd_action(params: Dict[str, Any]) -> Dict[str, Any]:
    action = params.get("op")
    if action not in {"start", "stop", "restart", "enable", "disable", "status"}:
        raise ValidationError(f"Unsupported systemd operation: {action!r}")
    allow_protected = action == "status"
    unit = validate_unit_name(params.get("unit", ""), allow_protected=allow_protected)
    return _run_command(["systemctl", action, unit], timeout=60)


def handle_systemd_list(_: Dict[str, Any]) -> Dict[str, Any]:
    return _run_command(
        ["systemctl", "list-units", "--type=service", "--all", "--no-pager", "--output=json"],
        timeout=30,
    )


def handle_journal_tail(params: Dict[str, Any]) -> Dict[str, Any]:
    unit = validate_unit_name(params.get("unit", ""), allow_protected=True)
    lines = int(params.get("lines", 50))
    lines = max(1, min(lines, 200))
    return _run_command(["journalctl", "-u", unit, "-n", str(lines), "--no-pager"], timeout=30)


def handle_network_diag(params: Dict[str, Any]) -> Dict[str, Any]:
    tool = params.get("tool")
    target = validate_network_target(params.get("target", ""))
    if tool == "ping":
        count = max(1, min(int(params.get("count", 4)), 6))
        return _run_command(["ping", "-c", str(count), "-W", "2", target], timeout=30)
    if tool == "tracepath":
        return _run_command(["tracepath", "-n", "-m", "15", target], timeout=45)
    raise ValidationError(f"Unsupported network diagnostic tool: {tool!r}")


def handle_docker_action(params: Dict[str, Any]) -> Dict[str, Any]:
    op = params.get("op")
    if op == "engine_start":
        return _run_command(["systemctl", "start", "docker.service"], timeout=60)
    if op == "engine_stop":
        return _run_command(["systemctl", "stop", "docker.service"], timeout=60)
    if op == "ps":
        return _run_command(["docker", "ps", "-a", "--format", "{{json .}}"], timeout=20)
    if op == "images":
        return _run_command(["docker", "images", "--format", "{{json .}}"], timeout=20)
    if op in {"start", "stop", "restart", "rm"}:
        container = validate_docker_ref(params.get("target", ""))
        return _run_command(["docker", op, container], timeout=60)
    if op == "logs":
        container = validate_docker_ref(params.get("target", ""))
        lines = max(10, min(int(params.get("lines", 100)), 300))
        return _run_command(["docker", "logs", "--tail", str(lines), container], timeout=20)
    raise ValidationError(f"Unsupported docker operation: {op!r}")


OperationHandler = Callable[[Dict[str, Any]], Dict[str, Any]]

ALLOWED_OPERATIONS: Dict[str, OperationHandler] = {
    "ping": handle_ping,
    "apt.update": handle_apt_update,
    "apt.install": handle_apt_install,
    "apt.remove": handle_apt_remove,
    "apt.upgrade": handle_apt_upgrade,
    "systemd.action": handle_systemd_action,
    "systemd.list": handle_systemd_list,
    "systemd.journal": handle_journal_tail,
    "network.diag": handle_network_diag,
    "docker.action": handle_docker_action,
}


def dispatch_request(raw_message: str) -> Dict[str, Any]:
    try:
        request = json.loads(raw_message)
    except json.JSONDecodeError:
        return {"ok": False, "error": "Invalid JSON request."}

    if not isinstance(request, dict):
        return {"ok": False, "error": "Request must be a JSON object."}

    action = request.get("action")
    params = request.get("params") or {}
    if not isinstance(action, str) or action not in ALLOWED_OPERATIONS:
        return {"ok": False, "error": f"Forbidden or unknown action: {action!r}"}
    if not isinstance(params, dict):
        return {"ok": False, "error": "params must be a JSON object."}

    try:
        result = ALLOWED_OPERATIONS[action](params)
        return {"ok": True, "data": result}
    except (ValidationError, ValueError) as exc:
        return {"ok": False, "error": str(exc)}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "Privileged command timed out."}
    except Exception as exc:
        return {"ok": False, "error": f"Execution failure: {exc}"}


async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    try:
        raw = await asyncio.wait_for(reader.readline(), timeout=10.0)
        if not raw:
            return
        response = await asyncio.to_thread(dispatch_request, raw.decode("utf-8"))
        writer.write(json.dumps(response).encode("utf-8") + b"\n")
        await writer.drain()
    finally:
        writer.close()
        await writer.wait_closed()


async def serve(socket_path: Path, service_group: str = "kaliwebos") -> None:
    socket_path.parent.mkdir(parents=True, exist_ok=True)
    if socket_path.exists():
        socket_path.unlink()

    server = await asyncio.start_unix_server(handle_client, path=str(socket_path))
    if grp is not None and pwd is not None:
        try:
            gid = grp.getgrnam(service_group).gr_gid
            uid = pwd.getpwnam("root").pw_uid
            os.chown(socket_path, uid, gid)
        except KeyError:
            pass
    os.chmod(socket_path, 0o660)

    async with server:
        await server.serve_forever()


def main() -> None:
    socket_env = os.environ.get("KALIWEBOS_HELPER_SOCKET", "/run/kaliwebos/helper.sock")
    group_env = os.environ.get("KALIWEBOS_SERVICE_GROUP", "kaliwebos")
    asyncio.run(serve(Path(socket_env), service_group=group_env))


if __name__ == "__main__":
    main()
