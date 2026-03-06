import os
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.core.security import decode_access_token
from app.models.device import Device
from app.models.user import User
from pydantic import BaseModel
from app.services.inference_manager import InferenceTaskManager

router = APIRouter()


class InferenceTaskStart(BaseModel):
    device_id: int


class InferenceTaskStatus(BaseModel):
    device_id: int
    status: str  # running/stopped/error
    fps: float = 0.0
    total_frames: int = 0
    events_detected: int = 0
    mode: str = "unknown"
    last_error: Optional[str] = None
    started_at: Optional[str] = None


def get_inference_manager(request: Request) -> InferenceTaskManager:
    manager = getattr(request.app.state, "inference_manager", None)
    if manager is None:
        raise HTTPException(status_code=503, detail="推理任务管理器未初始化")
    return manager


def _extract_bearer_token(auth_header: Optional[str]) -> Optional[str]:
    if not auth_header:
        return None
    if not auth_header.lower().startswith("bearer "):
        return None
    return auth_header.split(" ", 1)[1].strip()


def _resolve_stream_user(request: Request, db: Session, token: Optional[str]) -> User:
    access_token = token or _extract_bearer_token(request.headers.get("authorization"))
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="缺少认证令牌",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(access_token)
    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="无效的认证凭证",
            headers={"WWW-Authenticate": "Bearer"},
        )

    username = payload.get("sub")
    if not username:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="认证信息缺失",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="用户不存在或令牌已失效",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="用户已被禁用")
    return user


def _open_capture(cv2_module, source_url: str):
    source, is_local_camera = _resolve_capture_source(source_url)

    if is_local_camera:
        # USB 摄像头优先使用系统默认后端，不走 FFMPEG 网络流路径
        if os.name == "nt" and hasattr(cv2_module, "CAP_DSHOW"):
            capture = cv2_module.VideoCapture(source, cv2_module.CAP_DSHOW)
            if capture.isOpened():
                return capture
            capture.release()
        return cv2_module.VideoCapture(source)

    open_timeout_ms = 5000
    read_timeout_ms = 5000
    open_timeout_prop = getattr(cv2_module, "CAP_PROP_OPEN_TIMEOUT_MSEC", None)
    read_timeout_prop = getattr(cv2_module, "CAP_PROP_READ_TIMEOUT_MSEC", None)

    capture = None

    # OpenCV 新版本支持通过构造参数直接设置打开/读取超时
    if open_timeout_prop is not None and read_timeout_prop is not None:
        try:
            capture = cv2_module.VideoCapture(
                source,
                cv2_module.CAP_FFMPEG,
                [open_timeout_prop, open_timeout_ms, read_timeout_prop, read_timeout_ms],
            )
        except Exception:
            capture = None

    if capture is None:
        try:
            capture = cv2_module.VideoCapture(source, cv2_module.CAP_FFMPEG)
        except Exception:
            capture = cv2_module.VideoCapture(source)

        if open_timeout_prop is not None:
            try:
                capture.set(open_timeout_prop, open_timeout_ms)
            except Exception:
                pass
        if read_timeout_prop is not None:
            try:
                capture.set(read_timeout_prop, read_timeout_ms)
            except Exception:
                pass

    return capture


def _resolve_capture_source(source_url: str):
    source = str(source_url or "").strip()
    if source.isdigit():
        return int(source), True
    return source, False


@router.post("/start")
async def start_inference(
    task_data: InferenceTaskStart,
    manager: InferenceTaskManager = Depends(get_inference_manager),
    admin_user: User = Depends(require_admin)
):
    """启动推理任务"""
    _ = admin_user
    try:
        task_status = manager.start_task(task_data.device_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"启动推理任务失败: {exc}")

    return {"message": "推理任务已启动", "task": task_status}


@router.post("/stop")
async def stop_inference(
    task_data: InferenceTaskStart,
    manager: InferenceTaskManager = Depends(get_inference_manager),
    admin_user: User = Depends(require_admin)
):
    """停止推理任务"""
    _ = admin_user
    try:
        task_status = manager.stop_task(task_data.device_id)
    except KeyError as exc:
        detail = exc.args[0] if exc.args else "推理任务不存在"
        raise HTTPException(status_code=404, detail=detail)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"停止推理任务失败: {exc}")

    return {"message": "推理任务已停止", "task": task_status}


@router.get("/status/{device_id}", response_model=InferenceTaskStatus)
async def get_inference_status(
    device_id: int,
    manager: InferenceTaskManager = Depends(get_inference_manager),
    current_user: User = Depends(get_current_user)
):
    """获取推理任务状态"""
    _ = current_user
    return InferenceTaskStatus(**manager.get_status(device_id))


@router.get("/tasks")
async def list_inference_tasks(
    manager: InferenceTaskManager = Depends(get_inference_manager),
    current_user: User = Depends(get_current_user)
):
    """列出所有推理任务"""
    _ = current_user
    return {"tasks": manager.list_tasks()}


@router.get("/stream/{device_id}")
def stream_device_preview(
    device_id: int,
    request: Request,
    token: Optional[str] = Query(None, description="可选 JWT，便于 <img> 预览流使用"),
    db: Session = Depends(get_db),
):
    """输出设备 MJPEG 预览流，供前端监控画面展示。"""
    _ = _resolve_stream_user(request=request, db=db, token=token)

    device = db.query(Device).filter(Device.id == device_id).first()
    if device is None:
        raise HTTPException(status_code=404, detail="设备不存在")

    source_url = (device.source_url or "").strip()
    if not source_url:
        raise HTTPException(status_code=400, detail="设备视频源为空")

    # 仅鉴权和设备查询使用 DB，后续流媒体过程不占用连接池
    db.close()

    try:
        import cv2
    except Exception as exc:  # pragma: no cover - 依赖缺失兜底
        raise HTTPException(status_code=500, detail=f"OpenCV 不可用: {exc}")

    capture = _open_capture(cv2, source_url)
    if not capture.isOpened():
        capture.release()
        raise HTTPException(status_code=400, detail=f"无法打开视频源: {source_url}")

    frame_interval = 1.0 / max(1, int(settings.VIDEO_FPS))

    def frame_generator():
        nonlocal capture
        last_emit = 0.0
        try:
            while True:
                ret, frame = capture.read()
                if not ret:
                    time.sleep(0.2)
                    capture.release()
                    capture = _open_capture(cv2, source_url)
                    if not capture.isOpened():
                        break
                    continue

                now = time.time()
                if now - last_emit < frame_interval:
                    continue
                last_emit = now

                ok, encoded = cv2.imencode(".jpg", frame)
                if not ok:
                    continue

                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n"
                    + encoded.tobytes()
                    + b"\r\n"
                )
        finally:
            capture.release()

    return StreamingResponse(
        frame_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache"},
    )
