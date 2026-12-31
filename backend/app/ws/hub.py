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
        self.ui_sockets: dict[str, set[WebSocket]] = {}

    def add_ui_socket(self, user_id: str, websocket: WebSocket) -> None:
        """Register a connected UI WebSocket under its owning user_id."""
        if not user_id:
            return
        self.ui_sockets.setdefault(user_id, set()).add(websocket)

    def remove_ui_socket(self, user_id: str, websocket: WebSocket) -> None:
        """Unregister a UI WebSocket and prune the user bucket when empty."""
        sockets = self.ui_sockets.get(user_id)
        if not sockets:
            return
        sockets.discard(websocket)
        if not sockets:
            self.ui_sockets.pop(user_id, None)

    def set_runner(self, websocket: WebSocket, runner_id: str) -> None:
        self.runner_socket = websocket
        self.runner_id = runner_id

    def clear_runner(self, websocket: WebSocket) -> bool:
        if self.runner_socket is websocket:
            self.runner_socket = None
            self.runner_id = None
            return True
        return False

    async def _send_to_targets(self, targets: list[tuple[str, WebSocket]], event: dict[str, Any]) -> None:
        if not targets:
            return

        async def _send_one(uid: str, ws: WebSocket) -> tuple[str, WebSocket] | None:
            try:
                await asyncio.wait_for(ws.send_json(event), timeout=UI_BROADCAST_TIMEOUT_SECONDS)
                return None
            except Exception:  # noqa: BLE001
                return (uid, ws)

        results = await asyncio.gather(*(_send_one(uid, ws) for uid, ws in targets))
        for dead in results:
            if dead is not None:
                self.remove_ui_socket(dead[0], dead[1])

    async def broadcast_ui(self, event: dict[str, Any], *, user_id: str) -> None:
        """Send a run-scoped event strictly to sockets owned by `user_id`."""
        if not user_id:
            logger.warning("Dropped UI broadcast event=%s because user_id was empty.", event.get("type"))
            return
        sockets = self.ui_sockets.get(user_id)
        if not sockets:
            return
        await self._send_to_targets([(user_id, ws) for ws in list(sockets)], event)

    async def broadcast_all_ui(self, event: dict[str, Any]) -> None:
        """Send a global non-sensitive system event (e.g. runner.status) to all UI sockets."""
        targets = [(uid, ws) for uid, sockets in list(self.ui_sockets.items()) for ws in list(sockets)]
        await self._send_to_targets(targets, event)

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
