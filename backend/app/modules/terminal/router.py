from __future__ import annotations

import asyncio
import json
import os
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, Field

from app.core.config import settings
from app.modules.audit.service import record_audit
from app.modules.auth.dependencies import (
    AuthenticatedUser,
    get_current_user,
    require_role,
    verify_ws_session,
)
from app.modules.terminal.service import (
    TerminalLimitError,
    TerminalUnsupportedError,
    terminal_manager,
)

router = APIRouter(tags=["terminal"])


class CreateTerminalRequest(BaseModel):
    cols: int = Field(default=100, ge=20, le=300)
    rows: int = Field(default=30, ge=5, le=120)
    title: str | None = Field(default=None, max_length=32)


@router.get("/terminal/sessions")
async def list_terminal_sessions(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    sessions = terminal_manager.list_sessions(
        user_id=user.id,
        is_admin=(user.role == "admin"),
    )
    return {
        "items": sessions,
        "max_sessions": terminal_manager.max_sessions(),
    }


@router.post("/terminal/sessions", status_code=status.HTTP_201_CREATED)
async def create_terminal_session(
    payload: CreateTerminalRequest,
    user: AuthenticatedUser = Depends(require_role("admin", "operator")),
) -> dict:
    try:
        sess = terminal_manager.create_session(
            user_id=user.id,
            username=user.username,
            cols=payload.cols,
            rows=payload.rows,
            title=payload.title,
        )
    except TerminalLimitError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except TerminalUnsupportedError as exc:
        raise HTTPException(status_code=status.HTTP_501_NOT_IMPLEMENTED, detail=str(exc)) from exc

    record_audit(
        settings.resolved_db_path(),
        module="terminal",
        action="open_session",
        status="success",
        user_id=user.id,
        username=user.username,
        target=sess.id,
        ip_address=user.ip_address,
        details=f"PID={sess.pid}",
    )
    return {"session": sess.to_dict()}


@router.delete("/terminal/sessions/{session_id}")
async def close_terminal_session(
    session_id: str,
    user: AuthenticatedUser = Depends(require_role("admin", "operator")),
) -> dict:
    sess = terminal_manager.get_session(session_id)
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Terminal session not found.")
    if user.role != "admin" and sess.user_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot close another operator's terminal.")

    terminal_manager.close_session(session_id)
    record_audit(
        settings.resolved_db_path(),
        module="terminal",
        action="close_session",
        status="success",
        user_id=user.id,
        username=user.username,
        target=session_id,
        ip_address=user.ip_address,
    )
    return {"closed": session_id}


@router.websocket("/ws/terminal/{session_id}")
async def terminal_websocket(websocket: WebSocket, session_id: str) -> None:
    user = await verify_ws_session(websocket)
    if user is None or user.role not in {"admin", "operator"}:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    sess = terminal_manager.get_session(session_id)
    if not sess or sess.closed:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    if user.role != "admin" and sess.user_id != user.id:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    loop = asyncio.get_running_loop()
    output_queue: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=256)

    def _on_pty_readable() -> None:
        try:
            chunk = os.read(sess.master_fd, 4096)
            if not chunk:
                output_queue.put_nowait(None)
                return
            try:
                output_queue.put_nowait(chunk)
            except asyncio.QueueFull:
                pass
        except BlockingIOError:
            return
        except OSError:
            output_queue.put_nowait(None)

    loop.add_reader(sess.master_fd, _on_pty_readable)

    async def _sender() -> None:
        while True:
            chunk = await output_queue.get()
            if chunk is None:
                await websocket.send_json({"type": "exit", "reason": "Shell process exited."})
                break
            sess.touch()
            await websocket.send_json({
                "type": "output",
                "data": chunk.decode("utf-8", errors="replace"),
            })

    async def _receiver() -> None:
        while True:
            raw = await websocket.receive_text()
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                continue
            msg_type = msg.get("type")
            if msg_type == "input":
                data = msg.get("data", "")
                if isinstance(data, str) and data:
                    sess.touch()
                    os.write(sess.master_fd, data.encode("utf-8", errors="replace"))
            elif msg_type == "resize":
                cols = int(msg.get("cols", sess.cols))
                rows = int(msg.get("rows", sess.rows))
                terminal_manager.resize_session(session_id, cols, rows)

    sender_task = asyncio.create_task(_sender())
    receiver_task = asyncio.create_task(_receiver())
    try:
        done, pending = await asyncio.wait(
            {sender_task, receiver_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        for task in pending:
            task.cancel()
        for task in done:
            exc = task.exception()
            if exc and not isinstance(exc, (WebSocketDisconnect, asyncio.CancelledError)):
                raise exc
    except WebSocketDisconnect:
        pass
    finally:
        try:
            loop.remove_reader(sess.master_fd)
        except Exception:
            pass
