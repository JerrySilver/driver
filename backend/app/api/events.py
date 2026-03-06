from datetime import datetime, timedelta
from typing import List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import and_, func, or_

from app.core.database import get_db
from app.core.deps import get_current_user, require_admin
from app.models.event import BehaviorEvent
from app.models.user import User
from app.schemas.event import EventStatistics

router = APIRouter()


DISPOSITION_STATUSES = {"pending", "confirmed", "false_alarm", "ignored"}


class EventDispositionUpdate(BaseModel):
    status: Literal["pending", "confirmed", "false_alarm", "ignored"]
    note: Optional[str] = ""


class BatchEventDispositionUpdate(BaseModel):
    event_ids: List[int] = Field(default_factory=list, min_length=1, max_length=500)
    status: Literal["pending", "confirmed", "false_alarm", "ignored"]
    note: Optional[str] = ""


@router.get("/")
async def list_events(
    device_id: Optional[int] = None,
    event_type: Optional[str] = None,
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    has_media: Optional[bool] = Query(None, description="是否仅查询包含截图或视频证据的事件"),
    disposition_status: Optional[str] = Query(
        None,
        pattern="^(pending|confirmed|false_alarm|ignored)$",
        description="处置状态筛选",
    ),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """查询事件列表"""
    _ = current_user
    query = db.query(BehaviorEvent)
    
    # 条件筛选
    if device_id:
        query = query.filter(BehaviorEvent.device_id == device_id)
    if event_type:
        query = query.filter(BehaviorEvent.event_type == event_type)
    if start_time:
        query = query.filter(BehaviorEvent.created_at >= start_time)
    if end_time:
        query = query.filter(BehaviorEvent.created_at <= end_time)
    if has_media is not None:
        media_exists_filter = or_(
            and_(BehaviorEvent.snapshot_url.isnot(None), BehaviorEvent.snapshot_url != ""),
            and_(BehaviorEvent.video_url.isnot(None), BehaviorEvent.video_url != ""),
        )
        if has_media:
            query = query.filter(media_exists_filter)
        else:
            query = query.filter(~media_exists_filter)
    if disposition_status:
        if disposition_status == "pending":
            query = query.filter(
                or_(
                    BehaviorEvent.disposition_status == "pending",
                    BehaviorEvent.disposition_status.is_(None),
                    BehaviorEvent.disposition_status == "",
                )
            )
        else:
            query = query.filter(BehaviorEvent.disposition_status == disposition_status)
    
    # 总数
    total = query.count()
    
    # 分页
    offset = (page - 1) * page_size
    events = query.order_by(BehaviorEvent.created_at.desc()).offset(offset).limit(page_size).all()
    
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": events
    }


@router.get("/statistics/summary", response_model=EventStatistics)
async def get_statistics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取事件统计"""
    _ = current_user
    total_events = db.query(func.count(BehaviorEvent.id)).scalar()
    
    # 各类型统计
    fatigue_count = db.query(func.count(BehaviorEvent.id)).filter(
        BehaviorEvent.event_type == "fatigue"
    ).scalar()
    
    phone_use_count = db.query(func.count(BehaviorEvent.id)).filter(
        BehaviorEvent.event_type == "phone_use"
    ).scalar()
    
    no_seatbelt_count = db.query(func.count(BehaviorEvent.id)).filter(
        BehaviorEvent.event_type == "no_seatbelt"
    ).scalar()
    
    smoking_count = db.query(func.count(BehaviorEvent.id)).filter(
        BehaviorEvent.event_type == "smoking"
    ).scalar()
    
    # 今日统计
    today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    today_events = db.query(func.count(BehaviorEvent.id)).filter(
        BehaviorEvent.created_at >= today_start
    ).scalar()

    pending_events = db.query(func.count(BehaviorEvent.id)).filter(
        or_(
            BehaviorEvent.disposition_status == "pending",
            BehaviorEvent.disposition_status.is_(None),
            BehaviorEvent.disposition_status == "",
        )
    ).scalar()
    confirmed_events = db.query(func.count(BehaviorEvent.id)).filter(
        BehaviorEvent.disposition_status == "confirmed"
    ).scalar()
    false_alarm_events = db.query(func.count(BehaviorEvent.id)).filter(
        BehaviorEvent.disposition_status == "false_alarm"
    ).scalar()
    ignored_events = db.query(func.count(BehaviorEvent.id)).filter(
        BehaviorEvent.disposition_status == "ignored"
    ).scalar()
    handled_events = db.query(func.count(BehaviorEvent.id)).filter(
        BehaviorEvent.disposition_status.in_(["confirmed", "false_alarm", "ignored"])
    ).scalar()
    
    return EventStatistics(
        total_events=total_events or 0,
        fatigue_count=fatigue_count or 0,
        phone_use_count=phone_use_count or 0,
        no_seatbelt_count=no_seatbelt_count or 0,
        smoking_count=smoking_count or 0,
        today_events=today_events or 0,
        pending_events=pending_events or 0,
        confirmed_events=confirmed_events or 0,
        false_alarm_events=false_alarm_events or 0,
        ignored_events=ignored_events or 0,
        handled_events=handled_events or 0,
    )


@router.get("/statistics/trend")
async def get_trend_statistics(
    period: str = Query("week", pattern="^(today|week|month)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取趋势统计数据。"""
    _ = current_user
    now = datetime.now()

    if period == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        bucket_count = 24
        labels = [f"{hour:02d}:00" for hour in range(bucket_count)]
    elif period == "month":
        start = (now - timedelta(days=29)).replace(hour=0, minute=0, second=0, microsecond=0)
        bucket_count = 30
        labels = [(start + timedelta(days=idx)).strftime("%m-%d") for idx in range(bucket_count)]
    else:
        start = (now - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
        bucket_count = 7
        labels = [(start + timedelta(days=idx)).strftime("%m-%d") for idx in range(bucket_count)]

    series = {
        "fatigue": [0] * bucket_count,
        "phone_use": [0] * bucket_count,
        "no_seatbelt": [0] * bucket_count,
        "smoking": [0] * bucket_count,
        "total": [0] * bucket_count,
    }

    rows = db.query(BehaviorEvent.created_at, BehaviorEvent.event_type).filter(
        BehaviorEvent.created_at >= start,
        BehaviorEvent.created_at <= now
    ).all()

    for created_at, event_type in rows:
        if period == "today":
            bucket_index = created_at.hour
        else:
            bucket_index = (created_at.date() - start.date()).days

        if bucket_index < 0 or bucket_index >= bucket_count:
            continue

        if event_type in series:
            series[event_type][bucket_index] += 1
        series["total"][bucket_index] += 1

    return {
        "period": period,
        "start_time": start.isoformat(),
        "end_time": now.isoformat(),
        "labels": labels,
        "series": series,
    }


def _normalize_disposition_note(note: Optional[str]) -> Optional[str]:
    text = (note or "").strip()
    if not text:
        return None
    return text[:500]


@router.post("/{event_id}/disposition")
async def update_event_disposition(
    event_id: int,
    disposition_data: EventDispositionUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    """更新单条事件处置状态。"""
    event = db.query(BehaviorEvent).filter(BehaviorEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="事件不存在")

    next_status = disposition_data.status
    if next_status not in DISPOSITION_STATUSES:
        raise HTTPException(status_code=400, detail="无效的处置状态")

    event.disposition_status = next_status
    event.disposition_note = _normalize_disposition_note(disposition_data.note)

    if next_status == "pending":
        event.disposition_by = None
        event.disposition_at = None
    else:
        event.disposition_by = admin_user.id
        event.disposition_at = datetime.utcnow()

    db.commit()
    db.refresh(event)

    return {"message": "事件处置状态已更新", "item": event}


@router.post("/disposition/batch")
async def batch_update_event_disposition(
    disposition_data: BatchEventDispositionUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)
):
    """批量更新事件处置状态。"""
    if disposition_data.status not in DISPOSITION_STATUSES:
        raise HTTPException(status_code=400, detail="无效的处置状态")

    events = db.query(BehaviorEvent).filter(BehaviorEvent.id.in_(disposition_data.event_ids)).all()
    if not events:
        raise HTTPException(status_code=404, detail="未找到可处置事件")

    note = _normalize_disposition_note(disposition_data.note)
    updated_ids: List[int] = []
    disposition_at = datetime.utcnow()

    for event in events:
        event.disposition_status = disposition_data.status
        event.disposition_note = note
        if disposition_data.status == "pending":
            event.disposition_by = None
            event.disposition_at = None
        else:
            event.disposition_by = admin_user.id
            event.disposition_at = disposition_at
        updated_ids.append(event.id)

    db.commit()

    return {
        "message": "批量处置完成",
        "updated_count": len(updated_ids),
        "updated_ids": updated_ids,
    }


@router.get("/{event_id}")
async def get_event(
    event_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取事件详情"""
    _ = current_user
    event = db.query(BehaviorEvent).filter(BehaviorEvent.id == event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="事件不存在")
    return event
