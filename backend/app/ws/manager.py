import asyncio
import logging
from dataclasses import dataclass
from typing import Dict, Optional

from fastapi import WebSocket

logger = logging.getLogger(__name__)


@dataclass
class WebSocketClient:
    websocket: WebSocket
    user_id: int
    role: str
    device_id: Optional[int] = None


class EventWebSocketManager:
    """管理 WebSocket 连接并负责消息广播。"""

    def __init__(self, loop: asyncio.AbstractEventLoop):
        self._loop = loop
        self._clients: Dict[int, WebSocketClient] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, user_id: int, role: str, device_id: Optional[int] = None):
        await websocket.accept()
        client = WebSocketClient(
            websocket=websocket,
            user_id=user_id,
            role=role,
            device_id=device_id,
        )
        async with self._lock:
            self._clients[id(websocket)] = client
        return client

    async def disconnect(self, websocket: WebSocket):
        async with self._lock:
            self._clients.pop(id(websocket), None)

    async def update_subscription(self, websocket: WebSocket, device_id: Optional[int]):
        async with self._lock:
            client = self._clients.get(id(websocket))
            if client is not None:
                client.device_id = device_id

    async def publish(self, message: dict):
        async with self._lock:
            clients = list(self._clients.values())

        stale_client_ids = []
        for client in clients:
            if not self._should_send(client, message):
                continue
            try:
                await client.websocket.send_json(message)
            except Exception as exc:  # pragma: no cover - 网络层失败兜底
                stale_client_ids.append(id(client.websocket))
                logger.debug("推送 WebSocket 消息失败，准备移除连接: %s", exc)

        if stale_client_ids:
            async with self._lock:
                for client_id in stale_client_ids:
                    self._clients.pop(client_id, None)

    def publish_threadsafe(self, message: dict):
        if self._loop.is_closed():
            return

        future = asyncio.run_coroutine_threadsafe(self.publish(message), self._loop)

        def _on_done(done_future):
            try:
                done_future.result()
            except Exception as exc:  # pragma: no cover - 异步回调兜底日志
                logger.debug("WebSocket 异步发布失败: %s", exc)

        future.add_done_callback(_on_done)

    async def close_all(self):
        async with self._lock:
            clients = list(self._clients.values())
            self._clients.clear()

        for client in clients:
            try:
                await client.websocket.close(code=1001)
            except Exception:
                continue

    @staticmethod
    def _should_send(client: WebSocketClient, message: dict) -> bool:
        if client.device_id is None:
            return True

        payload = message.get("payload")
        if not isinstance(payload, dict):
            return True

        message_device_id = payload.get("device_id")
        if message_device_id is None:
            return True

        try:
            return int(message_device_id) == client.device_id
        except (TypeError, ValueError):
            return False
