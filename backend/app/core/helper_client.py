from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Dict


class HelperError(RuntimeError):
    """Raised when the privileged helper returns an error or is unreachable."""


class HelperClient:
    """Async JSON-RPC client communicating with kaliwebos-helper over Unix socket."""

    def __init__(self, socket_path: Path, timeout_seconds: float = 120.0) -> None:
        self.socket_path = socket_path
        self.timeout_seconds = timeout_seconds

    async def call(self, action: str, params: Dict[str, Any] | None = None) -> Dict[str, Any]:
        if not hasattr(asyncio, "open_unix_connection"):
            raise HelperError("Unix domain sockets are unavailable on this OS.")
        if not self.socket_path.exists():
            raise HelperError(f"Privileged helper socket not found: {self.socket_path}")

        payload = json.dumps({"action": action, "params": params or {}}).encode("utf-8") + b"\n"
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_unix_connection(str(self.socket_path)),
                timeout=5.0,
            )
        except OSError as exc:
            raise HelperError(f"Unable to connect to privileged helper: {exc}") from exc

        try:
            writer.write(payload)
            await writer.drain()
            raw_line = await asyncio.wait_for(reader.readline(), timeout=self.timeout_seconds)
        finally:
            writer.close()
            await writer.wait_closed()

        if not raw_line:
            raise HelperError("Privileged helper closed connection without response.")

        try:
            response = json.loads(raw_line.decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise HelperError("Malformed JSON response from privileged helper.") from exc

        if not response.get("ok"):
            raise HelperError(response.get("error", "Privileged operation failed."))
        return response.get("data", {})
