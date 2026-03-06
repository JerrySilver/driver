import asyncio
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.api import auth, devices, events, inference, system
from app.core.config import settings
from app.core.database import SessionLocal
from app.services.device_initializer import ensure_default_usb_camera
from app.services.inference_manager import InferenceTaskManager
from app.services.media_storage import get_event_media_storage
from app.services.schema_initializer import ensure_behavior_event_disposition_columns
from app.ws import events as ws_events
from app.ws.manager import EventWebSocketManager

# 配置日志
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

app = FastAPI(
    title="危险驾驶行为识别系统",
    description="基于 YOLOv8 + ResNet18 的危险驾驶行为识别系统",
    version="1.0.0"
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(auth.router, prefix="/api/auth", tags=["认证"])
app.include_router(devices.router, prefix="/api/devices", tags=["设备管理"])
app.include_router(events.router, prefix="/api/events", tags=["事件查询"])
app.include_router(inference.router, prefix="/api/inference", tags=["推理任务"])
app.include_router(system.router, prefix="/api/system", tags=["系统设置"])
app.include_router(ws_events.router, tags=["实时推送"])

media_storage = get_event_media_storage()
app.mount(
    "/media",
    StaticFiles(directory=str(media_storage.local_media_root), check_dir=False),
    name="media",
)


@app.get("/")
async def root():
    return {"message": "危险驾驶行为识别系统 API"}


@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.on_event("startup")
async def startup_event():
    logger.info("应用启动中...")
    loop = asyncio.get_running_loop()
    ensure_default_usb_camera(SessionLocal)
    ensure_behavior_event_disposition_columns(SessionLocal)
    app.state.ws_manager = EventWebSocketManager(loop)
    app.state.inference_manager = InferenceTaskManager(
        SessionLocal,
        publish_callback=app.state.ws_manager.publish_threadsafe,
    )
    logger.info("WebSocket 管理器已初始化")
    logger.info("推理任务管理器已初始化")


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("应用关闭中...")
    manager = getattr(app.state, "inference_manager", None)
    if manager is not None:
        manager.shutdown()
        logger.info("推理任务管理器已关闭")

    ws_manager = getattr(app.state, "ws_manager", None)
    if ws_manager is not None:
        await ws_manager.close_all()
        logger.info("WebSocket 管理器已关闭")
