from __future__ import annotations

import asyncio
from pathlib import Path
import sys
import pytest

from app.core.helper_client import HelperClient, HelperError
from kaliwebos_helper.server import serve


@pytest.mark.skipif(sys.platform == "win32", reason="Unix domain sockets require POSIX/Linux host")
def test_real_unix_socket_helper_roundtrip(tmp_path: Path) -> None:
    sock_path = Path("/tmp") / f"kw_test_{tmp_path.name}.sock"

    async def _exercise() -> None:
        server_task = asyncio.create_task(serve(sock_path, service_group="root"))
        try:
            for _ in range(30):
                if sock_path.exists():
                    break
                await asyncio.sleep(0.05)

            client = HelperClient(sock_path, timeout_seconds=10.0)
            pong = await client.call("ping", {})
            assert pong["pong"] is True

            with pytest.raises(HelperError):
                await client.call("shell.exec", {"cmd": "id"})
        finally:
            server_task.cancel()
            try:
                await server_task
            except asyncio.CancelledError:
                pass
            if sock_path.exists():
                sock_path.unlink()

    asyncio.run(_exercise())
