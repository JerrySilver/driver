from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List
from pathlib import Path

# backend 目录与项目根目录
BACKEND_DIR = Path(__file__).resolve().parent.parent.parent
PROJECT_ROOT = BACKEND_DIR.parent

# 配置文件读取规则：优先 backend/.env，不存在时兼容 root/.env
DEFAULT_ENV_FILE = BACKEND_DIR / ".env"
FALLBACK_ENV_FILE = PROJECT_ROOT / ".env"
ENV_FILE = DEFAULT_ENV_FILE if DEFAULT_ENV_FILE.exists() else FALLBACK_ENV_FILE


def _normalize_model_path(raw_path: str) -> str:
    """将模型路径规范化为绝对路径，兼容 .env 中的相对路径配置。"""
    value = str(raw_path or "").strip()
    if not value:
        return value

    path_obj = Path(value)
    if path_obj.is_absolute():
        return str(path_obj)

    # 兼容 Windows 绝对路径写法，如 C:\models\best.pt
    if len(value) >= 2 and value[1] == ":":
        return value

    return str((PROJECT_ROOT / path_obj).resolve())


class Settings(BaseSettings):
    # 数据库配置
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = ""
    DB_NAME: str = "driver_detection"
    
    @property
    def DATABASE_URL(self) -> str:
        return f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
    
    # JWT 配置
    JWT_SECRET_KEY: str = "your-secret-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    
    # MinIO 配置
    MINIO_ENDPOINT: str = "localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET_NAME: str = "driver-detection"
    MINIO_SECURE: bool = False
    
    # 模型路径
    YOLO_MODEL_PATH: str = str(PROJECT_ROOT / "ml" / "yolo" / "weights" / "best.pt")
    RESNET_MODEL_PATH: str = str(PROJECT_ROOT / "ml" / "resnet" / "weights" / "statefarm_resnet18.pth")
    
    # 推理配置
    DETECTION_CONFIDENCE: float = 0.5
    CLASSIFICATION_CONFIDENCE: float = 0.7
    VIDEO_FPS: int = 10
    FRAME_BUFFER_SIZE: int = 100
    INFERENCE_MODE: str = "auto"  # auto/yolo/mock
    INFERENCE_EVENT_COOLDOWN_SECONDS: int = 8
    INFERENCE_SIMULATION_INTERVAL_SECONDS: int = 12
    INFERENCE_FRAME_SAMPLE_INTERVAL: int = 3
    
    # 规则引擎配置
    FATIGUE_CONSECUTIVE_FRAMES: int = 30
    PHONE_USE_CONSECUTIVE_FRAMES: int = 15
    NO_SEATBELT_CONSECUTIVE_FRAMES: int = 20
    SMOKING_CONSECUTIVE_FRAMES: int = 15
    
    # 视频片段保存配置
    SAVE_VIDEO_BEFORE_SECONDS: int = 10
    SAVE_VIDEO_AFTER_SECONDS: int = 10
    
    # CORS 配置
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:3000"]
    
    # 日志配置
    LOG_LEVEL: str = "INFO"

    def model_post_init(self, __context):
        self.YOLO_MODEL_PATH = _normalize_model_path(self.YOLO_MODEL_PATH)
        self.RESNET_MODEL_PATH = _normalize_model_path(self.RESNET_MODEL_PATH)
    
    model_config = SettingsConfigDict(
        env_file=str(ENV_FILE),
        env_file_encoding='utf-8',
        case_sensitive=True,
        extra='ignore'
    )


settings = Settings()
