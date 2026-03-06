import shutil
import tempfile
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import or_, text
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import require_admin
from app.core.config import settings
from app.models.device import Device
from app.models.event import BehaviorEvent
from app.models.system_setting import SystemSetting
from app.models.user import User
from pydantic import BaseModel
from typing import Optional
from app.services.media_storage import get_event_media_storage

router = APIRouter()


class SettingUpdate(BaseModel):
    key: str
    value: str
    description: Optional[str] = ""


class MediaCleanupRequest(BaseModel):
    clear_db_links: bool = True
    dry_run: bool = False


@router.get("/settings")
async def get_settings(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    """获取所有系统设置"""
    _ = admin_user
    settings = db.query(SystemSetting).all()
    return {"settings": {s.key: s.value for s in settings}}


@router.get("/settings/{key}")
async def get_setting(
    key: str,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    """获取单个设置"""
    _ = admin_user
    setting = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if not setting:
        raise HTTPException(status_code=404, detail="设置不存在")
    return {"key": setting.key, "value": setting.value, "description": setting.description}


@router.post("/settings")
async def update_setting(
    setting_data: SettingUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    """更新或创建设置"""
    _ = admin_user
    setting = db.query(SystemSetting).filter(SystemSetting.key == setting_data.key).first()
    
    if setting:
        setting.value = setting_data.value
        if setting_data.description:
            setting.description = setting_data.description
    else:
        setting = SystemSetting(**setting_data.dict())
        db.add(setting)
    
    db.commit()
    db.refresh(setting)
    return {
        "message": "设置已更新",
        "setting": {
            "key": setting.key,
            "value": setting.value,
            "description": setting.description
        }
    }


def _count_files_and_bytes(root_dir: Path) -> tuple[int, int]:
    if not root_dir.exists():
        return 0, 0

    file_count = 0
    total_bytes = 0
    for path in root_dir.rglob("*"):
        if not path.is_file():
            continue
        file_count += 1
        try:
            total_bytes += path.stat().st_size
        except OSError:
            continue
    return file_count, total_bytes


def _status_level(status: str) -> int:
    if status == "error":
        return 2
    if status == "degraded":
        return 1
    return 0


def _merge_overall_status(checks: list[dict]) -> str:
    highest = 0
    for item in checks:
        highest = max(highest, _status_level(item.get("status", "ok")))
    if highest >= 2:
        return "error"
    if highest == 1:
        return "degraded"
    return "ok"


def _resolve_capture_source(source_url: str):
    source = str(source_url or "").strip()
    if source.isdigit():
        return int(source), True
    return source, False


def _probe_device_source(source_url: str, timeout_ms: int = 2000) -> dict:
    source_url = str(source_url or "").strip()
    if not source_url:
        return {"status": "error", "detail": "视频源为空"}

    try:
        import cv2
    except Exception as exc:
        return {"status": "error", "detail": f"OpenCV 不可用: {exc}"}

    capture = None
    try:
        source, is_local_camera = _resolve_capture_source(source_url)
        if is_local_camera:
            if hasattr(cv2, "CAP_DSHOW"):
                capture = cv2.VideoCapture(source, cv2.CAP_DSHOW)
                if not capture.isOpened():
                    capture.release()
                    capture = cv2.VideoCapture(source)
            else:
                capture = cv2.VideoCapture(source)
        else:
            open_timeout_prop = getattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC", None)
            read_timeout_prop = getattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC", None)

            if open_timeout_prop is not None and read_timeout_prop is not None:
                try:
                    capture = cv2.VideoCapture(
                        source,
                        cv2.CAP_FFMPEG,
                        [open_timeout_prop, timeout_ms, read_timeout_prop, timeout_ms],
                    )
                except Exception:
                    capture = None

            if capture is None:
                try:
                    capture = cv2.VideoCapture(source, cv2.CAP_FFMPEG)
                except Exception:
                    capture = cv2.VideoCapture(source)

                if open_timeout_prop is not None:
                    try:
                        capture.set(open_timeout_prop, timeout_ms)
                    except Exception:
                        pass
                if read_timeout_prop is not None:
                    try:
                        capture.set(read_timeout_prop, timeout_ms)
                    except Exception:
                        pass

        if capture is None or not capture.isOpened():
            return {"status": "error", "detail": "无法打开视频源"}

        ret, _ = capture.read()
        if ret:
            return {"status": "ok", "detail": "视频源可读"}
        return {"status": "degraded", "detail": "可连接但未读取到画面帧"}
    except Exception as exc:
        return {"status": "error", "detail": f"探测异常: {exc}"}
    finally:
        if capture is not None:
            capture.release()


@router.get("/diagnostics")
async def run_diagnostics(
    request: Request,
    include_device_probe: bool = Query(False, description="是否探测设备视频源可达性"),
    probe_limit: int = Query(5, ge=1, le=20, description="视频源探测设备数量上限"),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """系统运行诊断：用于快速定位超时/依赖缺失问题。"""
    _ = admin_user

    checks = []

    # 数据库连通性
    try:
        db.execute(text("SELECT 1"))
        checks.append({"name": "database", "status": "ok", "detail": "数据库连接正常"})
    except Exception as exc:
        checks.append({"name": "database", "status": "error", "detail": f"数据库不可用: {exc}"})

    # 模型文件
    yolo_exists = Path(settings.YOLO_MODEL_PATH).exists()
    resnet_exists = Path(settings.RESNET_MODEL_PATH).exists()
    model_status = "ok" if yolo_exists and resnet_exists else "degraded"
    checks.append(
        {
            "name": "models",
            "status": model_status,
            "detail": "模型文件检查完成",
            "meta": {
                "yolo_path": settings.YOLO_MODEL_PATH,
                "yolo_exists": yolo_exists,
                "resnet_path": settings.RESNET_MODEL_PATH,
                "resnet_exists": resnet_exists,
            },
        }
    )

    # 本地证据目录可写性
    storage = get_event_media_storage()
    media_root = storage.local_media_root
    media_ok = True
    media_error = ""
    try:
        media_root.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(prefix=".diag_", dir=media_root, delete=True):
            pass
    except Exception as exc:
        media_ok = False
        media_error = str(exc)

    checks.append(
        {
            "name": "media_storage",
            "status": "ok" if media_ok else "error",
            "detail": "本地证据目录可写" if media_ok else f"本地证据目录不可写: {media_error}",
            "meta": {"local_media_root": str(media_root)},
        }
    )

    # 管理器初始化情况
    inference_manager = getattr(request.app.state, "inference_manager", None)
    if inference_manager is None:
        checks.append({"name": "inference_manager", "status": "error", "detail": "推理任务管理器未初始化"})
    else:
        tasks = inference_manager.list_tasks()
        running_count = sum(1 for task in tasks if task.get("status") == "running")
        checks.append(
            {
                "name": "inference_manager",
                "status": "ok",
                "detail": "推理任务管理器已初始化",
                "meta": {"task_count": len(tasks), "running_task_count": running_count},
            }
        )

    ws_manager = getattr(request.app.state, "ws_manager", None)
    if ws_manager is None:
        checks.append({"name": "ws_manager", "status": "error", "detail": "WebSocket 管理器未初始化"})
    else:
        checks.append({"name": "ws_manager", "status": "ok", "detail": "WebSocket 管理器已初始化"})

    device_probe_results = []
    active_device_count = db.query(Device).filter(Device.is_active == 1).count()
    if include_device_probe:
        devices = (
            db.query(Device)
            .filter(Device.is_active == 1)
            .order_by(Device.id.asc())
            .limit(probe_limit)
            .all()
        )
        for device in devices:
            probe_result = _probe_device_source(device.source_url or "")
            device_probe_results.append(
                {
                    "id": device.id,
                    "name": device.name,
                    "source_url": device.source_url,
                    "probe_status": probe_result["status"],
                    "probe_detail": probe_result["detail"],
                }
            )

        check_status = _merge_overall_status([{"status": item["probe_status"]} for item in device_probe_results]) if device_probe_results else "ok"
        checks.append(
            {
                "name": "device_sources",
                "status": check_status,
                "detail": f"已探测 {len(device_probe_results)} 台启用设备的视频源",
                "meta": {
                    "active_device_count": active_device_count,
                    "probed_device_count": len(device_probe_results),
                    "probe_limit": probe_limit,
                },
            }
        )
    else:
        checks.append(
            {
                "name": "device_sources",
                "status": "ok",
                "detail": "未执行视频源探测（按需手动触发）",
                "meta": {
                    "active_device_count": active_device_count,
                    "probe_enabled": False,
                },
            }
        )

    return {
        "generated_at": datetime.utcnow().isoformat(),
        "overall_status": _merge_overall_status(checks),
        "checks": checks,
        "device_probes": device_probe_results,
    }


@router.post("/media/cleanup")
async def cleanup_media(
    cleanup_data: MediaCleanupRequest,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    """手动清理本地证据文件，并可选清空数据库中的本地证据链接。"""
    _ = admin_user
    media_storage = get_event_media_storage()
    events_media_dir = media_storage.local_media_root / "events"

    file_count, total_bytes = _count_files_and_bytes(events_media_dir)
    local_media_filter = or_(
        BehaviorEvent.snapshot_url.like("/media/%"),
        BehaviorEvent.snapshot_url.like("media/%"),
        BehaviorEvent.video_url.like("/media/%"),
        BehaviorEvent.video_url.like("media/%"),
    )

    cleared_event_count = 0
    if cleanup_data.clear_db_links:
        if cleanup_data.dry_run:
            cleared_event_count = db.query(BehaviorEvent).filter(local_media_filter).count()
        else:
            events = db.query(BehaviorEvent).filter(local_media_filter).all()
            for event in events:
                changed = False
                if (event.snapshot_url or "").startswith(("/media/", "media/")):
                    event.snapshot_url = None
                    changed = True
                if (event.video_url or "").startswith(("/media/", "media/")):
                    event.video_url = None
                    changed = True
                if changed:
                    cleared_event_count += 1
            if cleared_event_count > 0:
                db.commit()

    if not cleanup_data.dry_run:
        if events_media_dir.exists():
            try:
                shutil.rmtree(events_media_dir)
            except Exception as exc:
                raise HTTPException(status_code=500, detail=f"删除证据目录失败: {exc}")
        events_media_dir.mkdir(parents=True, exist_ok=True)

    return {
        "message": "手动清理完成" if not cleanup_data.dry_run else "清理预检查完成",
        "dry_run": cleanup_data.dry_run,
        "clear_db_links": cleanup_data.clear_db_links,
        "deleted_file_count": file_count,
        "deleted_total_bytes": total_bytes,
        "cleared_event_count": cleared_event_count,
        "media_root": str(events_media_dir),
    }
