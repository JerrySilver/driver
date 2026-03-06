from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import require_admin
from app.models.system_setting import SystemSetting
from app.models.user import User
from pydantic import BaseModel
from typing import Optional

router = APIRouter()


class SettingUpdate(BaseModel):
    key: str
    value: str
    description: Optional[str] = ""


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
