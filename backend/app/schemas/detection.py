from pydantic import BaseModel
from typing import List, Optional, Literal
from datetime import datetime


class BoundingBox(BaseModel):
    """边界框"""
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float
    class_name: str


class DetectionResult(BaseModel):
    """YOLOv8 检测结果"""
    frame_id: int
    timestamp: datetime
    boxes: List[BoundingBox]
    frame_width: int
    frame_height: int


class ClassificationResult(BaseModel):
    """ResNet18 分类结果"""
    frame_id: int
    timestamp: datetime
    class_name: str
    confidence: float
    probabilities: dict  # 所有类别的概率


class FrameMeta(BaseModel):
    """帧元数据"""
    frame_id: int
    timestamp: datetime
    device_id: int
    source: str  # rtsp/usb/file


class InferenceEvent(BaseModel):
    """推理产生的事件"""
    event_type: Literal["fatigue", "phone_use", "no_seatbelt", "smoking"]
    confidence: float
    timestamp: datetime
    frame_id: int
    detection_result: Optional[DetectionResult] = None
    classification_result: Optional[ClassificationResult] = None
    extra_data: dict = {}
