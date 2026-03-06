from sqlalchemy import Column, Integer, String, DateTime, Text
from sqlalchemy.sql import func
from app.core.database import Base


class Device(Base):
    __tablename__ = "devices"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    device_type = Column(String(20))  # rtsp/usb
    source_url = Column(String(255))  # RTSP URL 或 USB 设备路径
    location = Column(String(200))
    description = Column(Text)
    is_active = Column(Integer, default=1)
    status = Column(String(20), default="offline")  # online/offline/error
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
