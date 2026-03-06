"""
规则引擎：将检测和分类结果转换为危险行为事件
"""
from typing import List, Optional, Dict
from collections import deque
from datetime import datetime


class RuleEngine:
    """规则引擎"""
    
    def __init__(self, config: dict):
        self.config = config
        
        # 连续帧计数器
        self.fatigue_frames = deque(maxlen=config.get("fatigue_consecutive_frames", 30))
        self.phone_frames = deque(maxlen=config.get("phone_consecutive_frames", 15))
        self.seatbelt_frames = deque(maxlen=config.get("seatbelt_consecutive_frames", 20))
        self.smoking_frames = deque(maxlen=config.get("smoking_consecutive_frames", 15))
        
        # 阈值
        self.detection_confidence = config.get("detection_confidence", 0.5)
        self.classification_confidence = config.get("classification_confidence", 0.7)
    
    def check_phone_use(self, detection_boxes: list, classification_result: Optional[dict]) -> Optional[dict]:
        """检查手机使用"""
        # 规则1: YOLOv8 检测到 phone
        phone_detected = any(
            box["class_name"] == "phone" and box["confidence"] > self.detection_confidence
            for box in detection_boxes
        )
        
        # 规则2: ResNet18 分类为 c1-c4 (手机相关)
        phone_classified = False
        if classification_result:
            phone_classes = ["c1", "c2", "c3", "c4"]
            if classification_result["class_name"] in phone_classes:
                if classification_result["confidence"] > self.classification_confidence:
                    phone_classified = True
        
        # 判定
        if phone_detected or phone_classified:
            self.phone_frames.append(1)
        else:
            self.phone_frames.append(0)
        
        # 连续帧判定
        if sum(self.phone_frames) >= len(self.phone_frames) * 0.8:  # 80% 的帧检测到
            confidence = max(
                max([box["confidence"] for box in detection_boxes if box["class_name"] == "phone"], default=0),
                classification_result["confidence"] if classification_result and phone_classified else 0
            )
            return {
                "event_type": "phone_use",
                "confidence": confidence,
                "source": "phone_detected" if phone_detected else "classification"
            }
        
        return None
    
    def check_fatigue(self, detection_boxes: list) -> Optional[dict]:
        """检查疲劳驾驶"""
        # 规则: 检测到 face + 面部状态异常
        # TODO: 需要实现面部关键点检测或面部状态分类
        # 这里简化处理，实际需要更复杂的逻辑
        
        face_detected = any(
            box["class_name"] == "face" and box["confidence"] > self.detection_confidence
            for box in detection_boxes
        )
        
        if face_detected:
            # TODO: 分析面部状态（闭眼、低头、打哈欠）
            # 这里需要额外的模型或算法
            pass
        
        return None
    
    def check_no_seatbelt(self, detection_boxes: list, classification_result: Optional[dict]) -> Optional[dict]:
        """检查未系安全带"""
        # 规则: 检测 driver_region + 安全带状态分类
        # TODO: 需要训练安全带分类器或使用 YOLOv8 检测安全带
        
        driver_region_detected = any(
            box["class_name"] == "driver_region" and box["confidence"] > self.detection_confidence
            for box in detection_boxes
        )
        
        if driver_region_detected:
            # TODO: 分类安全带状态
            pass
        
        return None
    
    def check_smoking(self, detection_boxes: list) -> Optional[dict]:
        """检查抽烟"""
        # 规则: 检测到 cigarette
        cigarette_detected = any(
            box["class_name"] == "cigarette" and box["confidence"] > self.detection_confidence
            for box in detection_boxes
        )
        
        if cigarette_detected:
            self.smoking_frames.append(1)
        else:
            self.smoking_frames.append(0)
        
        # 连续帧判定
        if sum(self.smoking_frames) >= len(self.smoking_frames) * 0.7:
            confidence = max([
                box["confidence"] for box in detection_boxes 
                if box["class_name"] == "cigarette"
            ])
            return {
                "event_type": "smoking",
                "confidence": confidence,
                "source": "cigarette_detected"
            }
        
        return None
    
    def process(self, detection_boxes: list, classification_result: Optional[dict]) -> List[dict]:
        """处理检测结果，返回事件列表"""
        events = []
        
        # 检查各类危险行为
        phone_event = self.check_phone_use(detection_boxes, classification_result)
        if phone_event:
            events.append(phone_event)
        
        fatigue_event = self.check_fatigue(detection_boxes)
        if fatigue_event:
            events.append(fatigue_event)
        
        seatbelt_event = self.check_no_seatbelt(detection_boxes, classification_result)
        if seatbelt_event:
            events.append(seatbelt_event)
        
        smoking_event = self.check_smoking(detection_boxes)
        if smoking_event:
            events.append(smoking_event)
        
        return events
