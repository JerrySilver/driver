import io
import logging
import re
import socket
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

from app.core.config import BACKEND_DIR, settings

logger = logging.getLogger(__name__)


class EventMediaStorage:
    """事件媒体存储：本地落盘为主，MinIO 上传为可选增强。"""

    def __init__(self):
        self._local_media_root = BACKEND_DIR / "storage"
        self._events_root = self._local_media_root / "events"
        self._events_root.mkdir(parents=True, exist_ok=True)

        self._minio_client = None
        self._minio_ready = False
        self._minio_checked = False

    @property
    def local_media_root(self) -> Path:
        return self._local_media_root

    def save_snapshot(
        self,
        frame,
        *,
        device_id: int,
        event_type: str,
        event_time: datetime,
        frame_index: int,
    ) -> Optional[str]:
        try:
            import cv2
        except Exception as exc:
            logger.warning("保存截图失败（OpenCV 不可用）: %s", exc)
            return None

        relative_path = self._build_relative_path(
            media_kind="snapshots",
            device_id=device_id,
            event_type=event_type,
            event_time=event_time,
            frame_index=frame_index,
            ext="jpg",
        )
        abs_path = self._local_media_root / relative_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
            if not ok:
                return None
            abs_path.write_bytes(encoded.tobytes())
            self._try_upload_to_minio(relative_path=relative_path, content=encoded.tobytes(), content_type="image/jpeg")
            return self._to_public_url(relative_path)
        except Exception as exc:
            logger.warning("保存事件截图失败: %s", exc)
            return None

    def save_clip(
        self,
        frames: Iterable,
        *,
        fps: int,
        device_id: int,
        event_type: str,
        event_time: datetime,
        frame_index: int,
    ) -> Optional[str]:
        frame_list = list(frames)
        if not frame_list:
            return None

        try:
            import cv2
        except Exception as exc:
            logger.warning("保存视频失败（OpenCV 不可用）: %s", exc)
            return None

        relative_path = self._build_relative_path(
            media_kind="clips",
            device_id=device_id,
            event_type=event_type,
            event_time=event_time,
            frame_index=frame_index,
            ext="mp4",
        )
        abs_path = self._local_media_root / relative_path
        abs_path.parent.mkdir(parents=True, exist_ok=True)

        first_frame = frame_list[0]
        height, width = first_frame.shape[:2]
        fps_value = max(1, int(fps or 1))

        writer = cv2.VideoWriter(
            str(abs_path),
            cv2.VideoWriter_fourcc(*"mp4v"),
            float(fps_value),
            (width, height),
        )

        if not writer.isOpened():
            logger.warning("无法创建视频写入器: %s", abs_path)
            return None

        try:
            for frame in frame_list:
                if frame is None:
                    continue
                h, w = frame.shape[:2]
                if h != height or w != width:
                    frame = cv2.resize(frame, (width, height))
                writer.write(frame)
        finally:
            writer.release()

        if not abs_path.exists() or abs_path.stat().st_size == 0:
            return None

        try:
            content = abs_path.read_bytes()
            self._try_upload_to_minio(relative_path=relative_path, content=content, content_type="video/mp4")
        except Exception as exc:
            logger.debug("读取本地视频用于上传失败（忽略）: %s", exc)

        return self._to_public_url(relative_path)

    def _build_relative_path(
        self,
        *,
        media_kind: str,
        device_id: int,
        event_type: str,
        event_time: datetime,
        frame_index: int,
        ext: str,
    ) -> Path:
        safe_event_type = self._sanitize_segment(event_type)
        day_part = event_time.strftime("%Y%m%d")
        time_part = event_time.strftime("%H%M%S")
        filename = f"{time_part}_{safe_event_type}_f{int(frame_index)}.{ext}"
        return Path("events") / media_kind / day_part / f"device_{int(device_id)}" / filename

    @staticmethod
    def _sanitize_segment(value: str) -> str:
        text = str(value or "unknown").strip().lower()
        text = re.sub(r"[^a-z0-9_\-]+", "_", text)
        return text or "unknown"

    @staticmethod
    def _to_public_url(relative_path: Path) -> str:
        normalized = str(relative_path).replace("\\", "/")
        return f"/media/{normalized}"

    def _try_upload_to_minio(self, *, relative_path: Path, content: bytes, content_type: str) -> None:
        client = self._get_minio_client()
        if client is None:
            return

        try:
            object_name = str(relative_path).replace("\\", "/")
            payload = io.BytesIO(content)
            client.put_object(
                bucket_name=settings.MINIO_BUCKET_NAME,
                object_name=object_name,
                data=payload,
                length=len(content),
                content_type=content_type,
            )
        except Exception as exc:
            logger.debug("上传 MinIO 失败，继续使用本地文件: %s", exc)

    def _get_minio_client(self):
        if self._minio_checked:
            return self._minio_client if self._minio_ready else None

        self._minio_checked = True

        try:
            from minio import Minio
        except Exception:
            self._minio_ready = False
            self._minio_client = None
            return None

        try:
            if not self._is_minio_endpoint_reachable(settings.MINIO_ENDPOINT):
                self._minio_ready = False
                self._minio_client = None
                return None

            client = Minio(
                endpoint=settings.MINIO_ENDPOINT,
                access_key=settings.MINIO_ACCESS_KEY,
                secret_key=settings.MINIO_SECRET_KEY,
                secure=bool(settings.MINIO_SECURE),
            )

            if not client.bucket_exists(settings.MINIO_BUCKET_NAME):
                client.make_bucket(settings.MINIO_BUCKET_NAME)

            self._minio_client = client
            self._minio_ready = True
            logger.info("MinIO 可用，事件媒体将同步上传到桶 %s", settings.MINIO_BUCKET_NAME)
            return self._minio_client
        except Exception as exc:
            self._minio_ready = False
            self._minio_client = None
            logger.info("MinIO 不可用，事件媒体将仅保存到本地: %s", exc)
            return None

    @staticmethod
    def _is_minio_endpoint_reachable(endpoint: str) -> bool:
        host, port = EventMediaStorage._parse_endpoint(endpoint)
        if not host:
            return False

        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except Exception:
            return False

    @staticmethod
    def _parse_endpoint(endpoint: str):
        text = str(endpoint or "").strip()
        if not text:
            return "", 9000

        if "://" in text:
            text = text.split("://", 1)[1]

        if "/" in text:
            text = text.split("/", 1)[0]

        if ":" in text:
            host, port_text = text.rsplit(":", 1)
            try:
                return host, int(port_text)
            except Exception:
                return host, 9000

        return text, 9000


_media_storage_instance: Optional[EventMediaStorage] = None


def get_event_media_storage() -> EventMediaStorage:
    global _media_storage_instance
    if _media_storage_instance is None:
        _media_storage_instance = EventMediaStorage()
    return _media_storage_instance
