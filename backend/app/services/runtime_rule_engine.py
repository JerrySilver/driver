from math import ceil
from typing import Dict, List, Optional, Set

from app.core.config import settings
from app.services.runtime_classifier import DriverStateClassifier


class RuntimeRuleEngine:
    """运行时规则引擎：融合检测结果与分类结果，输出行为事件。"""

    PHONE_LABELS: Set[str] = {"phone", "cell_phone", "mobile_phone", "phone_use"}
    SMOKING_LABELS: Set[str] = {"cigarette", "smoking", "smoke"}
    FATIGUE_LABELS: Set[str] = {"fatigue", "drowsy", "sleepy", "yawn", "eyes_closed", "closed_eyes", "head_down"}
    NO_SEATBELT_LABELS: Set[str] = {"no_seatbelt", "seatbelt_off", "unbelted"}
    SEATBELT_ON_LABELS: Set[str] = {"seatbelt", "seat_belt", "belt", "seatbelt_on"}
    FACE_LABELS: Set[str] = {"face"}
    DRIVER_REGION_LABELS: Set[str] = {"driver_region"}

    @staticmethod
    def normalize_label(label: str) -> str:
        return str(label).strip().lower().replace(" ", "_").replace("-", "_")

    def derive_events(
        self,
        task,
        detections: List[dict],
        classification: Optional[dict],
        frame_sample_interval: int,
    ) -> List[dict]:
        events: List[dict] = []

        phone_conf = self._max_confidence_for_labels(detections, self.PHONE_LABELS)
        smoking_conf = self._max_confidence_for_labels(detections, self.SMOKING_LABELS)
        fatigue_direct_conf = self._max_confidence_for_labels(detections, self.FATIGUE_LABELS)
        no_seatbelt_direct_conf = self._max_confidence_for_labels(detections, self.NO_SEATBELT_LABELS)
        seatbelt_on_conf = self._max_confidence_for_labels(detections, self.SEATBELT_ON_LABELS)
        face_conf = self._max_confidence_for_labels(detections, self.FACE_LABELS)
        driver_region_conf = self._max_confidence_for_labels(detections, self.DRIVER_REGION_LABELS)

        phone_cls_hit = DriverStateClassifier.is_phone_related(classification, settings.CLASSIFICATION_CONFIDENCE)
        phone_cls_conf = float(classification.get("confidence", 0.0)) if phone_cls_hit else 0.0

        phone_required = self._required_hits(settings.PHONE_USE_CONSECUTIVE_FRAMES, frame_sample_interval)
        phone_hit = phone_conf >= settings.DETECTION_CONFIDENCE or phone_cls_hit
        task._phone_counter = task._phone_counter + 1 if phone_hit else 0
        if task._phone_counter >= phone_required:
            events.append(
                {
                    "event_type": "phone_use",
                    "confidence": max(phone_conf, phone_cls_conf),
                    "source": "rule_engine_classification" if phone_cls_conf > phone_conf else "rule_engine_detection",
                    "class_name": classification.get("class_name") if phone_cls_conf > phone_conf and classification else "phone",
                }
            )
            task._phone_counter = 0

        smoking_required = self._required_hits(settings.SMOKING_CONSECUTIVE_FRAMES, frame_sample_interval)
        smoking_hit = smoking_conf >= settings.DETECTION_CONFIDENCE
        task._smoking_counter = task._smoking_counter + 1 if smoking_hit else 0
        if task._smoking_counter >= smoking_required:
            events.append(
                {
                    "event_type": "smoking",
                    "confidence": smoking_conf,
                    "source": "rule_engine_detection",
                    "class_name": "cigarette",
                }
            )
            task._smoking_counter = 0

        fatigue_required = self._required_hits(settings.FATIGUE_CONSECUTIVE_FRAMES, frame_sample_interval)
        fatigue_hit = fatigue_direct_conf >= settings.DETECTION_CONFIDENCE or (
            driver_region_conf >= settings.DETECTION_CONFIDENCE and face_conf <= 0
        )
        task._fatigue_counter = task._fatigue_counter + 1 if fatigue_hit else 0
        if task._fatigue_counter >= fatigue_required:
            events.append(
                {
                    "event_type": "fatigue",
                    "confidence": max(fatigue_direct_conf, 0.6 if face_conf <= 0 else 0.0, driver_region_conf * 0.8),
                    "source": "rule_engine_detection",
                    "class_name": "fatigue" if fatigue_direct_conf > 0 else "face_missing",
                }
            )
            task._fatigue_counter = 0

        no_seatbelt_required = self._required_hits(settings.NO_SEATBELT_CONSECUTIVE_FRAMES, frame_sample_interval)
        no_seatbelt_hit = no_seatbelt_direct_conf >= settings.DETECTION_CONFIDENCE or (
            driver_region_conf >= settings.DETECTION_CONFIDENCE and seatbelt_on_conf <= 0
        )
        task._no_seatbelt_counter = task._no_seatbelt_counter + 1 if no_seatbelt_hit else 0
        if task._no_seatbelt_counter >= no_seatbelt_required:
            events.append(
                {
                    "event_type": "no_seatbelt",
                    "confidence": max(no_seatbelt_direct_conf, 0.58 if seatbelt_on_conf <= 0 else 0.0, driver_region_conf * 0.8),
                    "source": "rule_engine_detection",
                    "class_name": "no_seatbelt" if no_seatbelt_direct_conf > 0 else "seatbelt_missing",
                }
            )
            task._no_seatbelt_counter = 0

        return events

    def _max_confidence_for_labels(self, detections: List[dict], labels: Set[str]) -> float:
        labels_normalized = {self.normalize_label(label) for label in labels}
        max_confidence = 0.0

        for detection in detections:
            label = detection.get("class_name_normalized") or detection.get("class_name") or ""
            normalized_label = self.normalize_label(label)
            if normalized_label not in labels_normalized:
                continue

            try:
                conf = float(detection.get("confidence", 0.0))
            except (TypeError, ValueError):
                continue
            max_confidence = max(max_confidence, conf)

        return max_confidence

    @staticmethod
    def required_hits(consecutive_frames: int, sample_interval: int) -> int:
        sample_interval_safe = max(1, int(sample_interval))
        return max(1, ceil(max(1, int(consecutive_frames)) / sample_interval_safe))

    def _required_hits(self, consecutive_frames: int, sample_interval: int) -> int:
        return self.required_hits(consecutive_frames, sample_interval)

    @staticmethod
    def merge_events_by_type(events: List[dict]) -> List[dict]:
        merged: Dict[str, dict] = {}
        for event in events:
            event_type = event.get("event_type")
            if not event_type:
                continue

            try:
                confidence = float(event.get("confidence", 0.0))
            except (TypeError, ValueError):
                confidence = 0.0

            current = merged.get(event_type)
            if current is None or confidence > float(current.get("confidence", 0.0)):
                merged[event_type] = event

        return list(merged.values())
