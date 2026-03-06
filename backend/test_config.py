"""测试配置是否正确加载"""
from app.core.config import settings
import os
from pathlib import Path

print("=" * 60)
print("配置测试")
print("=" * 60)

# 检查当前工作目录
print(f"\n当前工作目录: {os.getcwd()}")

# 检查 .env 文件路径（与 app.core.config 保持一致）
BACKEND_DIR = Path(__file__).resolve().parent
default_env_file = BACKEND_DIR / ".env"
fallback_env_file = BACKEND_DIR.parent / ".env"
loaded_env_file = default_env_file if default_env_file.exists() else fallback_env_file

print(f"backend/.env 是否存在: {default_env_file.exists()} ({default_env_file})")
print(f"root/.env 是否存在: {fallback_env_file.exists()} ({fallback_env_file})")
print(f"当前加载配置文件: {loaded_env_file}")

# 打印配置
print(f"\n数据库配置:")
print(f"  DB_HOST: {settings.DB_HOST}")
print(f"  DB_PORT: {settings.DB_PORT}")
print(f"  DB_USER: {settings.DB_USER}")
print(f"  DB_PASSWORD: {'*' * len(settings.DB_PASSWORD) if settings.DB_PASSWORD else '(空)'}")
print(f"  DB_NAME: {settings.DB_NAME}")
print(f"\n数据库连接字符串:")
print(f"  {settings.DATABASE_URL}")

print("\n" + "=" * 60)
