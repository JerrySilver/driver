# 部署指南

## 开发环境部署

### 1. 环境准备
- Python 3.9+
- Node.js 16+
- MySQL 8.0+
- MinIO (可选)

### 2. 后端部署

```bash
cd backend
pip install -r requirements.txt
cp ../.env.example .env
# 编辑 .env 配置数据库等信息
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. 前端部署

```bash
cd frontend
npm install
npm run dev
```

### 4. 数据库初始化

```bash
# 创建数据库
mysql -u root -p < docs/init.sql

# 创建测试账号与初始化数据
cd backend
python init_db.py
```

## 生产环境部署

当前仓库尚未包含 `deploy/` 目录和 Docker Compose 配置文件，此部分为后续规划。

### 手动部署

1. 后端使用 Gunicorn + Uvicorn
2. 前端构建后使用 Nginx 托管
3. 数据库使用 MySQL 主从复制
4. 使用 Redis 做缓存
5. 使用 MinIO 存储文件

生产部署配置待补充后再更新本节。
