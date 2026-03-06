from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, Text, JSON
from sqlalchemy.sql import func
from app.core.database import Base


class BehaviorEvent(Base):
    __tablename__ = "behavior_events"
    
    id = Column(Integer, primary_key=True, index=True)
    device_id = Column(Integer, ForeignKey("devices.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    event_type = Column(String(20), nullable=False, index=True)  # fatigue/phone_use/no_seatbelt/smoking
    confidence = Column(Float, nullable=False)
    snapshot_url = Column(String(500))
    video_url = Column(String(500))
    extra_data = Column(JSON)  # 存储检测和分类的原始结果
    disposition_status = Column(String(20), nullable=False, default="pending", index=True)
    disposition_note = Column(Text)
    disposition_by = Column(Integer, ForeignKey("users.id"), index=True)
    disposition_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now(), index=True)
