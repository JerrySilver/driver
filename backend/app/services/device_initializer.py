import logging

from sqlalchemy.orm import sessionmaker

from app.models.device import Device

logger = logging.getLogger(__name__)

DEFAULT_USB_CAMERA_NAME = "本机默认摄像头"
DEFAULT_USB_CAMERA_SOURCE = "0"


def ensure_default_usb_camera(session_factory: sessionmaker) -> None:
    """确保系统中至少存在一个可用的本机 USB 摄像头设备（索引 0）。"""
    db = session_factory()
    try:
        existing = (
            db.query(Device)
            .filter(
                Device.device_type == "usb",
                Device.source_url == DEFAULT_USB_CAMERA_SOURCE,
            )
            .first()
        )
        if existing:
            if not int(existing.is_active or 0):
                existing.is_active = 1
                db.commit()
            return

        name = DEFAULT_USB_CAMERA_NAME
        counter = 2
        while db.query(Device).filter(Device.name == name).first():
            name = f"{DEFAULT_USB_CAMERA_NAME}-{counter}"
            counter += 1

        device = Device(
            name=name,
            device_type="usb",
            source_url=DEFAULT_USB_CAMERA_SOURCE,
            location="本机设备",
            description="自动创建：电脑自带摄像头（索引 0）",
            is_active=1,
            status="offline",
        )
        db.add(device)
        db.commit()
        logger.info("已创建默认 USB 摄像头设备: %s(source=%s)", device.name, device.source_url)
    except Exception as exc:
        db.rollback()
        logger.warning("创建默认 USB 摄像头设备失败: %s", exc)
    finally:
        db.close()
