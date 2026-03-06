import asyncio
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.database import SessionLocal
from app.core.security import decode_access_token
from app.models.user import User

router = APIRouter()
logger = logging.getLogger(__name__)


def _extract_token(websocket: WebSocket) -> Optional[str]:
    token = websocket.query_params.get("token")
    if token:
        return token.strip()

    authorization = websocket.headers.get("authorization")
    if authorization and authorization.lower().startswith("bearer "):
        return authorization.split(" ", 1)[1].strip()

    return None


def _parse_optional_device_id(raw_value) -> Optional[int]:
    if raw_value in (None, ""):
        return None
    try:
        return int(raw_value)
    except (TypeError, ValueError):
        return None


def _authenticate_user(token: str) -> Optional[dict]:
    payload = decode_access_token(token)
    if payload is None:
        return None

    username = payload.get("sub")
    if not username:
        return None

    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == username).first()
        if user is None or not user.is_active:
            return None

        role_value = user.role.value if hasattr(user.role, "value") else str(user.role)
        return {
            "id": user.id,
            "username": user.username,
            "role": role_value,
        }
    finally:
        db.close()


def _now_iso() -> str:
    return datetime.utcnow().isoformat()


@router.websocket("/ws/events")
async def websocket_events(websocket: WebSocket):
    token = _extract_token(websocket)
    if not token:
        await websocket.close(code=1008, reason="未授权")
        return

    user_info = _authenticate_user(token)
    if user_info is None:
        await websocket.close(code=1008, reason="认证失败")
        return

    ws_manager = getattr(websocket.app.state, "ws_manager", None)
    if ws_manager is None:
        await websocket.close(code=1011, reason="WebSocket 服务未初始化")
        return

    device_filter = _parse_optional_device_id(websocket.query_params.get("device_id"))
    await ws_manager.connect(
        websocket=websocket,
        user_id=user_info["id"],
        role=user_info["role"],
        device_id=device_filter,
    )

    await websocket.send_json(
        {
            "type": "connected",
            "payload": {
                "user_id": user_info["id"],
                "role": user_info["role"],
                "device_id": device_filter,
            },
            "timestamp": _now_iso(),
        }
    )

    inference_manager = getattr(websocket.app.state, "inference_manager", None)
    if inference_manager is not None:
        tasks = inference_manager.list_tasks()
        if device_filter is not None:
            tasks = [task for task in tasks if task.get("device_id") == device_filter]
        await websocket.send_json(
            {
                "type": "task_snapshot",
                "payload": {"tasks": tasks},
                "timestamp": _now_iso(),
            }
        )

    try:
        while True:
            try:
                message = await asyncio.wait_for(websocket.receive_json(), timeout=30)
            except asyncio.TimeoutError:
                await websocket.send_json({"type": "ping", "timestamp": _now_iso()})
                continue

            if not isinstance(message, dict):
                continue

            message_type = message.get("type")
            if message_type == "ping":
                await websocket.send_json({"type": "pong", "timestamp": _now_iso()})
                continue

            if message_type == "subscribe":
                device_filter = _parse_optional_device_id(message.get("device_id"))
                await ws_manager.update_subscription(websocket, device_filter)
                await websocket.send_json(
                    {
                        "type": "subscribed",
                        "payload": {"device_id": device_filter},
                        "timestamp": _now_iso(),
                    }
                )
                continue

            await websocket.send_json(
                {
                    "type": "error",
                    "payload": {"message": "不支持的消息类型"},
                    "timestamp": _now_iso(),
                }
            )
    except WebSocketDisconnect:
        pass
    except Exception as exc:  # pragma: no cover - 连接层异常日志
        logger.debug("WebSocket 连接异常: %s", exc)
    finally:
        await ws_manager.disconnect(websocket)
