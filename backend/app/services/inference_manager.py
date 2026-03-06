import logging
import os
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Deque, Dict, List, Optional, Tuple

from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.models.device import Device
from app.models.event import BehaviorEvent
from app.services.media_storage import get_event_media_storage
from app.services.runtime_classifier import DriverStateClassifier
from app.services.runtime_rule_engine import RuntimeRuleEngine

logger = logging.getLogger(__name__)


class YoloRuntimeDetector:
    """YOLO 运行时检测器：负责检测框输出与类别到事件映射。"""

    EVENT_MAPPING = {
        "phone": "phone_use",
        "cell_phone": "phone_use",
        "mobile_phone": "phone_use",
        "phone_use": "phone_use",
        "cigarette": "smoking",
        "smoking": "smoking",
        "fatigue": "fatigue",
        "drowsy": "fatigue",
        "sleepy": "fatigue",
        "yawn": "fatigue",
        "eyes_closed": "fatigue",
        "closed_eyes": "fatigue",
        "head_down": "fatigue",
        "no_seatbelt": "no_seatbelt",
        "seatbelt_off": "no_seatbelt",
        "unbelted": "no_seatbelt",
    }

    def __init__(self, model_path: str, confidence: float):
        from ultralytics import YOLO  # 延迟导入，避免无依赖时影响服务启动

        self.model = YOLO(model_path)
        self.confidence = confidence

        model_names = self.model.names
        if isinstance(model_names, dict):
            self.class_names = {idx: str(name) for idx, name in model_names.items()}
        else:
            self.class_names = {idx: str(name) for idx, name in enumerate(model_names)}

    @staticmethod
    def normalize_label(label: str) -> str:
        return str(label).strip().lower().replace(" ", "_").replace("-", "_")

    def detect_events(self, frame) -> Tuple[List[dict], List[dict]]:
        results = self.model.predict(source=frame, conf=self.confidence, verbose=False)

        events_by_type: Dict[str, dict] = {}
        detections: List[dict] = []

        for result in results:
            boxes = result.boxes
            if boxes is None:
                continue

            xyxy = boxes.xyxy.tolist()
            confs = boxes.conf.tolist()
            clss = boxes.cls.tolist()

            for idx, cls_id in enumerate(clss):
                class_name = self.class_names.get(int(cls_id), str(int(cls_id)))
                normalized_name = self.normalize_label(class_name)
                conf = float(confs[idx])
                coords = xyxy[idx]

                detections.append(
                    {
                        "class_name": class_name,
                        "class_name_normalized": normalized_name,
                        "confidence": conf,
                        "box": [float(v) for v in coords],
                    }
                )

                event_type = self.EVENT_MAPPING.get(normalized_name)
                if not event_type:
                    continue

                existing = events_by_type.get(event_type)
                if existing is None or conf > existing["confidence"]:
                    events_by_type[event_type] = {
                        "event_type": event_type,
                        "confidence": conf,
                        "source": "yolo_class_map",
                        "class_name": class_name,
                        "class_name_normalized": normalized_name,
                    }

        return list(events_by_type.values()), detections


@dataclass
class TaskRuntime:
    device_id: int
    source_url: str
    status: str = "stopped"
    fps: float = 0.0
    total_frames: int = 0
    events_detected: int = 0
    mode: str = "unknown"
    last_error: Optional[str] = None
    started_at: Optional[datetime] = None
    stopped_at: Optional[datetime] = None
    _thread: Optional[threading.Thread] = field(default=None, repr=False)
    _stop_event: threading.Event = field(default_factory=threading.Event, repr=False)
    _cooldowns: Dict[str, float] = field(default_factory=dict, repr=False)
    _sim_index: int = field(default=0, repr=False)
    _phone_counter: int = field(default=0, repr=False)
    _smoking_counter: int = field(default=0, repr=False)
    _fatigue_counter: int = field(default=0, repr=False)
    _no_seatbelt_counter: int = field(default=0, repr=False)
    _frame_buffer: Deque[dict] = field(default_factory=deque, repr=False)
    _pending_clip_jobs: List[dict] = field(default_factory=list, repr=False)

    def snapshot(self) -> dict:
        return {
            "device_id": self.device_id,
            "status": self.status,
            "fps": round(self.fps, 2),
            "total_frames": self.total_frames,
            "events_detected": self.events_detected,
            "mode": self.mode,
            "last_error": self.last_error,
            "started_at": self.started_at.isoformat() if self.started_at else None,
        }


class InferenceTaskManager:
    """推理任务管理器：提供任务生命周期控制和事件持久化。"""

    SUPPORTED_EVENT_TYPES = {"fatigue", "phone_use", "no_seatbelt", "smoking"}

    def __init__(self, session_factory: sessionmaker, publish_callback: Optional[Callable[[dict], None]] = None):
        self._session_factory = session_factory
        self._tasks: Dict[int, TaskRuntime] = {}
        self._lock = threading.RLock()
        self._publish_callback = publish_callback
        self._rule_engine = RuntimeRuleEngine()
        self._classifier: Optional[DriverStateClassifier] = None
        self._classifier_lock = threading.Lock()
        self._media_storage = get_event_media_storage()

    def start_task(self, device_id: int) -> dict:
        with self._lock:
            task = self._tasks.get(device_id)
            if task and task.status == "running":
                raise RuntimeError("推理任务已在运行")

        db = self._session_factory()
        try:
            device = db.query(Device).filter(Device.id == device_id).first()
            if not device:
                raise ValueError("设备不存在")

            task = TaskRuntime(
                device_id=device.id,
                source_url=device.source_url or "",
                status="running",
                started_at=datetime.utcnow(),
            )
            task._stop_event.clear()

            worker = threading.Thread(
                target=self._run_task,
                args=(task,),
                name=f"inference-device-{device.id}",
                daemon=True,
            )
            task._thread = worker

            with self._lock:
                self._tasks[device.id] = task

            device.status = "online"
            db.commit()

            worker.start()
            logger.info("设备 %s 推理任务已启动", device.id)
            snapshot = self._snapshot_task(task)
            self._publish("task_status", snapshot)
            return snapshot
        finally:
            db.close()

    def stop_task(self, device_id: int) -> dict:
        with self._lock:
            task = self._tasks.get(device_id)
            if task is None:
                raise KeyError("推理任务不存在")

            if task.status != "running":
                task.status = "stopped"
                snapshot = task.snapshot()
                self._publish("task_status", snapshot)
                return snapshot

            task._stop_event.set()
            worker = task._thread

        if worker and worker.is_alive():
            worker.join(timeout=5)

        with self._lock:
            task.status = "stopped" if task.status != "error" else task.status
            task.fps = 0.0
            task.stopped_at = datetime.utcnow()

        self._update_device_status(device_id, "offline")
        logger.info("设备 %s 推理任务已停止", device_id)
        snapshot = self._snapshot_task(task)
        self._publish("task_status", snapshot)
        return snapshot

    def get_status(self, device_id: int) -> dict:
        with self._lock:
            task = self._tasks.get(device_id)
            if task is None:
                return {
                    "device_id": device_id,
                    "status": "stopped",
                    "fps": 0.0,
                    "total_frames": 0,
                    "events_detected": 0,
                    "mode": "unknown",
                    "last_error": None,
                    "started_at": None,
                }
            return task.snapshot()

    def list_tasks(self) -> List[dict]:
        with self._lock:
            return [task.snapshot() for task in self._tasks.values()]

    def shutdown(self):
        with self._lock:
            running_ids = [device_id for device_id, task in self._tasks.items() if task.status == "running"]

        for device_id in running_ids:
            try:
                self.stop_task(device_id)
            except Exception as exc:  # pragma: no cover - 关闭过程保底日志
                logger.exception("关闭推理任务 %s 失败: %s", device_id, exc)

    def _run_task(self, task: TaskRuntime):
        db = self._session_factory()
        capture = None
        detector = None

        try:
            detector, mode = self._build_detector()
            task.mode = mode
            self._publish("task_status", self._snapshot_task(task))

            if mode == "yolo":
                import cv2

                capture = self._open_video_capture(task.source_url)
                if not capture.isOpened():
                    raise RuntimeError(f"无法打开视频源: {task.source_url}")

                self._run_yolo_loop(task, db, capture, detector)
            else:
                self._run_simulation_loop(task, db)
        except Exception as exc:
            logger.exception("设备 %s 推理任务异常: %s", task.device_id, exc)
            with self._lock:
                task.status = "error"
                task.last_error = str(exc)
                task.fps = 0.0
                task.stopped_at = datetime.utcnow()
            self._update_device_status(task.device_id, "error")
            self._publish("task_status", self._snapshot_task(task))
        finally:
            if capture is not None:
                capture.release()
            db.close()

            with self._lock:
                if task.status == "running":
                    task.status = "stopped"
                    task.fps = 0.0
                    task.stopped_at = datetime.utcnow()
                    self._update_device_status(task.device_id, "offline")
                snapshot = task.snapshot()

            self._publish("task_status", snapshot)

    def _run_yolo_loop(self, task: TaskRuntime, db, capture, detector: YoloRuntimeDetector):
        frame_sample_interval = max(1, settings.INFERENCE_FRAME_SAMPLE_INTERVAL)
        clip_fps = max(1, int(settings.VIDEO_FPS or 1))
        before_frame_count = max(0, int(settings.SAVE_VIDEO_BEFORE_SECONDS or 0) * clip_fps)
        after_frame_count = max(0, int(settings.SAVE_VIDEO_AFTER_SECONDS or 0) * clip_fps)
        buffer_limit = max(1, int(settings.FRAME_BUFFER_SIZE or 1))
        buffer_maxlen = max(1, min(before_frame_count + 1, buffer_limit))

        with self._lock:
            task._frame_buffer = deque(maxlen=buffer_maxlen)
            task._pending_clip_jobs = []

        processed_frames = 0
        window_start = time.time()
        classifier = self._get_classifier()
        buffer_interval = 1.0 / clip_fps
        last_buffer_ts = 0.0

        try:
            while not task._stop_event.is_set():
                ret, frame = capture.read()
                if not ret:
                    # 轻量重连逻辑
                    time.sleep(0.2)
                    capture.release()
                    capture = self._open_video_capture(task.source_url)
                    continue

                with self._lock:
                    task.total_frames += 1
                    frame_index = task.total_frames

                now_ts = time.time()
                if now_ts - last_buffer_ts >= buffer_interval:
                    buffered_frame = frame.copy()
                    with self._lock:
                        task._frame_buffer.append({"frame": buffered_frame, "frame_index": frame_index})
                    self._collect_post_frames(db=db, task=task, frame=buffered_frame)
                    last_buffer_ts = now_ts

                if frame_index % frame_sample_interval != 0:
                    continue

                direct_events, detections = detector.detect_events(frame)
                classification = self._classify_driver_state(
                    frame=frame,
                    detections=detections,
                    classifier=classifier,
                )
                rule_events = self._rule_engine.derive_events(
                    task=task,
                    detections=detections,
                    classification=classification,
                    frame_sample_interval=frame_sample_interval,
                )
                events = self._rule_engine.merge_events_by_type(direct_events + rule_events)

                for event in events:
                    self._persist_event_with_cooldown(
                        db=db,
                        task=task,
                        event_type=event["event_type"],
                        confidence=event["confidence"],
                        metadata={
                            "mode": "yolo",
                            "source": event.get("source", "yolo"),
                            "class_name": event.get("class_name"),
                            "class_name_normalized": event.get("class_name_normalized"),
                            "classification": classification,
                            "frame_index": frame_index,
                            "detections": detections[:20],
                        },
                        frame=frame,
                        frame_index=frame_index,
                        clip_fps=clip_fps,
                        before_frame_count=before_frame_count,
                        after_frame_count=after_frame_count,
                    )

                processed_frames += 1
                elapsed = time.time() - window_start
                if elapsed >= 1:
                    with self._lock:
                        task.fps = processed_frames / elapsed
                    processed_frames = 0
                    window_start = time.time()
                    self._publish("task_status", self._snapshot_task(task))
        finally:
            self._flush_pending_clip_jobs(db=db, task=task, clip_fps=clip_fps)

    def _run_simulation_loop(self, task: TaskRuntime, db):
        interval = max(1, settings.INFERENCE_SIMULATION_INTERVAL_SECONDS)
        event_cycle = [
            ("fatigue", 0.78),
            ("phone_use", 0.81),
            ("no_seatbelt", 0.74),
            ("smoking", 0.76),
        ]

        last_emit = time.time()
        while not task._stop_event.is_set():
            time.sleep(1)

            with self._lock:
                task.total_frames += max(1, settings.VIDEO_FPS)
                task.fps = float(settings.VIDEO_FPS)
            self._publish("task_status", self._snapshot_task(task))

            now = time.time()
            if now - last_emit < interval:
                continue

            event_type, confidence = event_cycle[task._sim_index % len(event_cycle)]
            task._sim_index += 1

            self._persist_event_with_cooldown(
                db=db,
                task=task,
                event_type=event_type,
                confidence=confidence,
                metadata={
                    "mode": "simulation",
                    "note": "模型不可用时的演示事件",
                    "frame_index": task.total_frames,
                },
            )
            last_emit = now

    def _persist_event_with_cooldown(
        self,
        db,
        task: TaskRuntime,
        event_type: str,
        confidence: float,
        metadata: dict,
        frame=None,
        frame_index: Optional[int] = None,
        clip_fps: Optional[int] = None,
        before_frame_count: int = 0,
        after_frame_count: int = 0,
    ):
        if event_type not in self.SUPPORTED_EVENT_TYPES:
            return

        now = time.time()
        cooldown = max(0, settings.INFERENCE_EVENT_COOLDOWN_SECONDS)

        with self._lock:
            last_ts = task._cooldowns.get(event_type, 0.0)
            if now - last_ts < cooldown:
                return
            task._cooldowns[event_type] = now

        metadata_payload = dict(metadata or {})
        effective_clip_fps = max(1, int(clip_fps or settings.VIDEO_FPS or 1))
        before_seconds = round(max(0, int(before_frame_count or 0)) / effective_clip_fps, 2)
        after_seconds = round(max(0, int(after_frame_count or 0)) / effective_clip_fps, 2)

        if frame is not None and frame_index is not None:
            metadata_payload.setdefault("clip_fps", effective_clip_fps)
            metadata_payload.setdefault("clip_before_seconds", before_seconds)
            metadata_payload.setdefault("clip_after_seconds", after_seconds)
            metadata_payload.setdefault("clip_event_offset_seconds", before_seconds)

        event_time = datetime.utcnow()
        snapshot_url = None
        if frame is not None and frame_index is not None:
            snapshot_url = self._media_storage.save_snapshot(
                frame,
                device_id=task.device_id,
                event_type=event_type,
                event_time=event_time,
                frame_index=frame_index,
            )

        event = BehaviorEvent(
            device_id=task.device_id,
            user_id=None,
            event_type=event_type,
            confidence=float(confidence),
            snapshot_url=snapshot_url,
            video_url=None,
            extra_data=metadata_payload,
            disposition_status="pending",
            disposition_note=None,
            disposition_by=None,
            disposition_at=None,
        )
        db.add(event)
        db.commit()
        db.refresh(event)

        if frame is not None and frame_index is not None:
            self._queue_clip_capture(
                db=db,
                task=task,
                event=event,
                frame=frame,
                frame_index=frame_index,
                clip_fps=effective_clip_fps,
                before_frame_count=max(0, int(before_frame_count or 0)),
                after_frame_count=max(0, int(after_frame_count or 0)),
                event_time=event_time,
            )

        with self._lock:
            task.events_detected += 1
            task_snapshot = task.snapshot()

        self._publish("behavior_event", self._serialize_event(event))
        self._publish("task_status", task_snapshot)

    def _queue_clip_capture(
        self,
        db,
        task: TaskRuntime,
        event: BehaviorEvent,
        frame,
        frame_index: int,
        clip_fps: int,
        before_frame_count: int,
        after_frame_count: int,
        event_time: datetime,
    ):
        with self._lock:
            buffered_items = list(task._frame_buffer)

        if before_frame_count > 0:
            buffered_items = buffered_items[-before_frame_count:]
        else:
            buffered_items = []

        clip_frames = [item["frame"].copy() for item in buffered_items if item.get("frame") is not None]
        if not buffered_items or int(buffered_items[-1].get("frame_index") or -1) != int(frame_index):
            clip_frames.append(frame.copy())

        if not clip_frames:
            clip_frames = [frame.copy()]

        if after_frame_count <= 0:
            self._finalize_clip_job(
                db=db,
                event_id=event.id,
                device_id=task.device_id,
                event_type=event.event_type,
                frames=clip_frames,
                clip_fps=clip_fps,
                event_time=event_time,
                frame_index=frame_index,
            )
            db.refresh(event)
            return

        with self._lock:
            task._pending_clip_jobs.append(
                {
                    "event_id": event.id,
                    "device_id": task.device_id,
                    "event_type": event.event_type,
                    "frames": clip_frames,
                    "remaining_after_frames": after_frame_count,
                    "clip_fps": clip_fps,
                    "event_time": event_time,
                    "frame_index": frame_index,
                }
            )

    def _collect_post_frames(self, db, task: TaskRuntime, frame):
        with self._lock:
            if not task._pending_clip_jobs:
                return

            pending_jobs: List[dict] = []
            ready_jobs: List[dict] = []

            for job in task._pending_clip_jobs:
                remaining = int(job.get("remaining_after_frames", 0))
                if remaining > 0:
                    job["frames"].append(frame.copy())
                    job["remaining_after_frames"] = remaining - 1

                if int(job.get("remaining_after_frames", 0)) <= 0:
                    ready_jobs.append(job)
                else:
                    pending_jobs.append(job)

            task._pending_clip_jobs = pending_jobs

        for job in ready_jobs:
            self._finalize_clip_job(
                db=db,
                event_id=job["event_id"],
                device_id=job["device_id"],
                event_type=job["event_type"],
                frames=job["frames"],
                clip_fps=job["clip_fps"],
                event_time=job["event_time"],
                frame_index=job["frame_index"],
            )

    def _flush_pending_clip_jobs(self, db, task: TaskRuntime, clip_fps: int):
        with self._lock:
            jobs = list(task._pending_clip_jobs)
            task._pending_clip_jobs = []

        for job in jobs:
            self._finalize_clip_job(
                db=db,
                event_id=job["event_id"],
                device_id=job["device_id"],
                event_type=job["event_type"],
                frames=job["frames"],
                clip_fps=int(job.get("clip_fps") or clip_fps or 1),
                event_time=job["event_time"],
                frame_index=job["frame_index"],
            )

    def _finalize_clip_job(
        self,
        db,
        *,
        event_id: int,
        device_id: int,
        event_type: str,
        frames: List,
        clip_fps: int,
        event_time: datetime,
        frame_index: int,
    ):
        video_url = self._media_storage.save_clip(
            frames,
            fps=clip_fps,
            device_id=device_id,
            event_type=event_type,
            event_time=event_time,
            frame_index=frame_index,
        )
        if not video_url:
            return

        event = db.query(BehaviorEvent).filter(BehaviorEvent.id == event_id).first()
        if event is None:
            return

        event.video_url = video_url
        db.commit()

    def _get_classifier(self) -> Optional[DriverStateClassifier]:
        with self._classifier_lock:
            if self._classifier is None:
                self._classifier = DriverStateClassifier(settings.RESNET_MODEL_PATH)
            return self._classifier

    def _classify_driver_state(self, frame, detections: List[dict], classifier: Optional[DriverStateClassifier]) -> Optional[dict]:
        if classifier is None or not classifier.ready:
            return None

        roi = self._crop_driver_region(frame, detections)
        if roi is None:
            return None

        return classifier.classify(roi)

    def _crop_driver_region(self, frame, detections: List[dict]):
        if frame is None:
            return None

        frame_height, frame_width = frame.shape[:2]
        best_box = None
        best_conf = 0.0

        for detection in detections:
            label = detection.get("class_name_normalized") or detection.get("class_name") or ""
            if YoloRuntimeDetector.normalize_label(label) != "driver_region":
                continue

            try:
                conf = float(detection.get("confidence", 0.0))
            except (TypeError, ValueError):
                conf = 0.0

            box = detection.get("box")
            if not isinstance(box, list) or len(box) != 4:
                continue

            if conf >= best_conf:
                best_conf = conf
                best_box = box

        if best_box is None:
            return None

        x1 = max(0, min(frame_width - 1, int(best_box[0])))
        y1 = max(0, min(frame_height - 1, int(best_box[1])))
        x2 = max(x1 + 1, min(frame_width, int(best_box[2])))
        y2 = max(y1 + 1, min(frame_height, int(best_box[3])))

        if x2 - x1 < 10 or y2 - y1 < 10:
            return None

        return frame[y1:y2, x1:x2]

    def _build_detector(self) -> Tuple[Optional[YoloRuntimeDetector], str]:
        mode = settings.INFERENCE_MODE.lower()
        model_exists = Path(settings.YOLO_MODEL_PATH).exists()

        if mode == "mock":
            return None, "mock"

        if mode in ("auto", "yolo") and model_exists:
            try:
                detector = YoloRuntimeDetector(
                    model_path=settings.YOLO_MODEL_PATH,
                    confidence=settings.DETECTION_CONFIDENCE,
                )
                return detector, "yolo"
            except Exception as exc:
                if mode == "yolo":
                    raise RuntimeError(f"YOLO 模式初始化失败: {exc}") from exc
                logger.warning("YOLO 初始化失败，回退模拟模式: %s", exc)
                return None, "mock"

        if mode == "yolo" and not model_exists:
            raise RuntimeError(f"YOLO 模型文件不存在: {settings.YOLO_MODEL_PATH}")

        return None, "mock"

    @staticmethod
    def _open_video_capture(source_url: str):
        import cv2

        source, is_local_camera = InferenceTaskManager._resolve_capture_source(source_url)

        if is_local_camera:
            if os.name == "nt" and hasattr(cv2, "CAP_DSHOW"):
                capture = cv2.VideoCapture(source, cv2.CAP_DSHOW)
                if capture.isOpened():
                    return capture
                capture.release()
            return cv2.VideoCapture(source)

        open_timeout_ms = 5000
        read_timeout_ms = 5000
        open_timeout_prop = getattr(cv2, "CAP_PROP_OPEN_TIMEOUT_MSEC", None)
        read_timeout_prop = getattr(cv2, "CAP_PROP_READ_TIMEOUT_MSEC", None)

        capture = None

        if open_timeout_prop is not None and read_timeout_prop is not None:
            try:
                capture = cv2.VideoCapture(
                    source,
                    cv2.CAP_FFMPEG,
                    [open_timeout_prop, open_timeout_ms, read_timeout_prop, read_timeout_ms],
                )
            except Exception:
                capture = None

        if capture is None:
            capture = cv2.VideoCapture(source, cv2.CAP_FFMPEG)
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

    @staticmethod
    def _resolve_capture_source(source_url: str):
        source = str(source_url or "").strip()
        if source.isdigit():
            return int(source), True
        return source, False

    def _update_device_status(self, device_id: int, status_value: str):
        db = self._session_factory()
        try:
            device = db.query(Device).filter(Device.id == device_id).first()
            if device:
                device.status = status_value
                db.commit()
        finally:
            db.close()

    def _snapshot_task(self, task: TaskRuntime) -> dict:
        with self._lock:
            return task.snapshot()

    def _publish(self, message_type: str, payload: dict):
        if self._publish_callback is None:
            return

        message = {
            "type": message_type,
            "payload": payload,
            "timestamp": datetime.utcnow().isoformat(),
        }
        try:
            self._publish_callback(message)
        except Exception as exc:  # pragma: no cover - 推送失败不影响主流程
            logger.debug("推送消息失败: %s", exc)

    @staticmethod
    def _serialize_event(event: BehaviorEvent) -> dict:
        return {
            "id": event.id,
            "device_id": event.device_id,
            "user_id": event.user_id,
            "event_type": event.event_type,
            "confidence": float(event.confidence),
            "snapshot_url": event.snapshot_url,
            "video_url": event.video_url,
            "extra_data": event.extra_data,
            "disposition_status": event.disposition_status,
            "disposition_note": event.disposition_note,
            "disposition_by": event.disposition_by,
            "disposition_at": event.disposition_at.isoformat() if event.disposition_at else None,
            "created_at": event.created_at.isoformat() if event.created_at else None,
        }
