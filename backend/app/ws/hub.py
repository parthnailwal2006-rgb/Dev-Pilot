"""Minimal WebSocket hub stub until Phase 10 wires live runner/UI sockets."""

from typing import Any


class RunnerHubStub:
    async def notify_runner(self, payload: dict[str, Any]) -> bool:
        """Return False when no live local Docker runner socket is connected."""
        _ = payload
        return False


hub = RunnerHubStub()
