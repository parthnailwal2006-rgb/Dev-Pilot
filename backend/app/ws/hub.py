"""Single-instance in-memory WebSocket connection hub (ADR-001, ADR-002)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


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
        dead: list[WebSocket] = []
        for ws in list(self.ui_sockets):
            try:
                await ws.send_json(event)
            except Exception:  # noqa: BLE001
                dead.append(ws)
        for ws in dead:
            self.ui_sockets.discard(ws)

    async def notify_runner(self, event: dict[str, Any]) -> bool:
        if self.runner_socket is None:
            return False
        try:
            await self.runner_socket.send_json(event)
            return True
        except Exception:  # noqa: BLE001
            logger.warning("Failed to send message to runner socket; clearing connection.")
            self.runner_socket = None
            self.runner_id = None
            return False


hub = ConnectionHub()
