"""Single-instance in-memory WebSocket connection hub (ADR-001, ADR-002)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)
UI_BROADCAST_TIMEOUT_SECONDS = 5.0


class ConnectionHub:
    """Manages the active local Docker runner socket and connected UI sockets."""

    def __init__(self) -> None:
        self.runner_socket: WebSocket | None = None
        self.runner_id: str | None = None
        self.ui_sockets: set[WebSocket] = set()

    def set_runner(self, websocket: WebSocket, runner_id: str) -> None:
        self.runner_socket = websocket
        self.runner_id = runner_id

    def clear_runner(self, websocket: WebSocket) -> bool:
        if self.runner_socket is websocket:
            self.runner_socket = None
            self.runner_id = None
            return True
        return False

    async def broadcast_ui(self, event: dict[str, Any]) -> None:
        sockets = list(self.ui_sockets)
        if not sockets:
            return

        async def _send_one(ws: WebSocket) -> WebSocket | None:
            try:
                await asyncio.wait_for(ws.send_json(event), timeout=UI_BROADCAST_TIMEOUT_SECONDS)
                return None
            except Exception:  # noqa: BLE001
                return ws

        results = await asyncio.gather(*(_send_one(ws) for ws in sockets))
        for dead_ws in results:
            if dead_ws is not None:
                self.ui_sockets.discard(dead_ws)

    async def notify_runner(self, event: dict[str, Any]) -> bool:
        ws = self.runner_socket
        if ws is None:
            return False
        try:
            await asyncio.wait_for(ws.send_json(event), timeout=UI_BROADCAST_TIMEOUT_SECONDS)
            return True
        except Exception:  # noqa: BLE001
            logger.warning("Failed to send message to runner socket; clearing connection.")
            self.clear_runner(ws)
            return False


hub = ConnectionHub()
