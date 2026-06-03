"""WebSocket endpoint streaming live detection events to the dashboard.

Auth: the access token is passed as a query parameter (``/ws/detections?token=...``)
because browsers cannot set Authorization headers on WebSocket connections.
"""

from __future__ import annotations

import asyncio
import json

import jwt
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.core.logging import get_logger
from app.core.security import decode_token

router = APIRouter()
log = get_logger("crs.ws")


class ConnectionManager:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._clients.add(ws)

    async def disconnect(self, ws: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(ws)

    async def broadcast(self, message: dict) -> None:
        data = json.dumps(message, default=str)
        async with self._lock:
            targets = list(self._clients)
        for ws in targets:
            try:
                await ws.send_text(data)
            except Exception:  # noqa: BLE001 - drop dead sockets
                await self.disconnect(ws)


manager = ConnectionManager()


def broadcast_threadsafe(loop: asyncio.AbstractEventLoop, message: dict) -> None:
    """Schedule a broadcast from a non-async thread (the camera worker)."""
    asyncio.run_coroutine_threadsafe(manager.broadcast(message), loop)


@router.websocket("/ws/detections")
async def detections_ws(websocket: WebSocket, token: str = Query(...)) -> None:
    try:
        decode_token(token, expected_type="access")
    except jwt.PyJWTError:
        await websocket.close(code=4401)
        return
    await manager.connect(websocket)
    try:
        while True:
            # We don't expect inbound messages; this keeps the socket open.
            await websocket.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
