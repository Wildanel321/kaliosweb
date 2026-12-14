from __future__ import annotations

import asyncio
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status

from app.core.config import settings
from app.modules.auth.dependencies import AuthenticatedUser, get_current_user, verify_ws_session
from app.modules.monitoring.service import collector
from app.modules.settings.service import get_runtime_settings

router = APIRouter(tags=["monitoring"])


@router.get("/monitoring/snapshot")
async def get_monitoring_snapshot(
    _: AuthenticatedUser = Depends(get_current_user),
) -> dict:
    snapshot = collector.collect_snapshot()
    return {
        "snapshot": snapshot,
        "history": list(collector.history),
    }


@router.websocket("/ws/monitoring")
async def monitoring_websocket(websocket: WebSocket) -> None:
    user = await verify_ws_session(websocket)
    if user is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    try:
        while True:
            snapshot = collector.collect_snapshot()
            await websocket.send_json({
                "type": "telemetry",
                "snapshot": snapshot,
                "history": list(collector.history),
            })
            interval = get_runtime_settings(settings.resolved_db_path()).monitoring_interval_seconds
            await asyncio.sleep(interval)
    except WebSocketDisconnect:
        return
    except asyncio.CancelledError:
        return
