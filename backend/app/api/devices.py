from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.device import Device
from app.models.user import User
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter()


class DeviceCreate(BaseModel):
    name: str
    device_type: str  # rtsp/usb
    source_url: str
    location: Optional[str] = ""
    description: Optional[str] = ""


class DeviceUpdate(BaseModel):
    name: Optional[str] = None
    source_url: Optional[str] = None
    location: Optional[str] = None
    description: Optional[str] = None
    is_active: Optional[int] = None


class DeviceResponse(BaseModel):
    id: int
    name: str
    device_type: str
    source_url: str
    location: Optional[str]
    description: Optional[str]
    is_active: int
    status: str
    
    class Config:
        from_attributes = True


@router.get("/", response_model=List[DeviceResponse])
async def list_devices(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取设备列表"""
    _ = current_user
    devices = db.query(Device).all()
    return devices


@router.post("/", response_model=DeviceResponse)
async def create_device(
    device_data: DeviceCreate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    """创建设备"""
    _ = admin_user
    new_device = Device(**device_data.dict())
    db.add(new_device)
    db.commit()
    db.refresh(new_device)
    return new_device


@router.get("/{device_id}", response_model=DeviceResponse)
async def get_device(
    device_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取设备详情"""
    _ = current_user
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="设备不存在")
    return device


@router.put("/{device_id}", response_model=DeviceResponse)
async def update_device(
    device_id: int,
    device_data: DeviceUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    """更新设备"""
    _ = admin_user
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="设备不存在")
    
    for key, value in device_data.dict(exclude_unset=True).items():
        setattr(device, key, value)
    
    db.commit()
    db.refresh(device)
    return device


@router.delete("/{device_id}")
async def delete_device(
    device_id: int,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    """删除设备"""
    _ = admin_user
    device = db.query(Device).filter(Device.id == device_id).first()
    if not device:
        raise HTTPException(status_code=404, detail="设备不存在")
    
    db.delete(device)
    db.commit()
    return {"message": "设备已删除"}
