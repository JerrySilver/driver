from pydantic import BaseModel
from datetime import datetime
from typing import Optional, Literal


class BehaviorEvent(BaseModel):
    """行为事件数据结构"""
    id: Optional[int] = None
    device_id: int
    user_id: Optional[int] = None
    event_type: Literal["fatigue", "phone_use", "no_seatbelt", "smoking"]
    confidence: float
    timestamp: datetime
    snapshot_url: Optional[str] = None
    video_url: Optional[str] = None
    extra_data: Optional[dict] = None
    disposition_status: str = "pending"
    disposition_note: Optional[str] = None
    disposition_by: Optional[int] = None
    disposition_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class EventQuery(BaseModel):
    """事件查询参数"""
    device_id: Optional[int] = None
    user_id: Optional[int] = None
    event_type: Optional[str] = None
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    page: int = 1
    page_size: int = 20


class EventStatistics(BaseModel):
    """事件统计"""
    total_events: int
    fatigue_count: int
    phone_use_count: int
    no_seatbelt_count: int
    smoking_count: int
    today_events: int
    pending_events: int = 0
    confirmed_events: int = 0
    false_alarm_events: int = 0
    ignored_events: int = 0
    handled_events: int = 0
