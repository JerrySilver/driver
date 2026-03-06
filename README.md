# 危险驾驶行为识别系统

基于 YOLOv8 + ResNet18 的危险驾驶行为识别系统

## 系统架构

- **后端**: FastAPI + MySQL + MinIO
- **前端**: Vue3 + Vite + Element Plus
- **算法**: YOLOv8 + ResNet18 + 规则引擎

## 识别行为

- 疲劳驾驶 (fatigue)
- 分心使用手机 (phone_use)
- 未系安全带 (no_seatbelt)
- 抽烟驾驶 (smoking)

## 快速开始

### 环境要求

- Python 3.9+
- Node.js 16+
- MySQL 8.0+
- MinIO (可选)

### 安装依赖

```bash
# 后端
cd backend
pip install -r requirements.txt

# 前端
cd frontend
npm install
```

### 配置环境变量

```bash
# 复制环境变量模板
cp .env.example backend/.env
# 编辑 backend/.env 文件配置数据库、MinIO 等
```

### 运行项目

```bash
# 后端
cd backend
python -m uvicorn app.main:app --reload

# 前端
cd frontend
npm run dev
```

## 项目结构

```
repo/
├── backend/        # FastAPI 后端
├── frontend/       # Vue3 前端
├── ml/            # 机器学习模块
└── docs/          # 文档
```

## 开发文档

详见 `docs/` 目录
