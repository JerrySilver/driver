# 快速启动指南

## 前置条件

确保已安装：
- Python 3.9+
- Node.js 16+
- MySQL 8.0+

## 1. 克隆项目

```bash
git clone <repository-url>
cd <project-directory>
```

## 2. 配置环境变量

```bash
cp .env.example backend/.env
# 编辑 backend/.env 文件，配置数据库连接等信息
```

## 3. 初始化数据库

```bash
# 方法1: 使用 SQL 脚本创建表结构
mysql -u root -p < docs/init.sql

# 方法2: 使用 Python 脚本（推荐，会自动创建测试账号）
cd backend
python init_db.py
```

初始化完成后，会自动创建以下测试账号：

**管理员账号**
- 用户名: `admin`
- 密码: `admin123`
- 权限: 管理员（可访问所有功能）

**驾驶员账号**
- 用户名: `driver`
- 密码: `driver123`
- 权限: 驾驶员（查看自己的数据）

## 4. 启动后端

```bash
cd backend

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 启动服务
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

后端将运行在 http://localhost:8000

## 5. 启动前端

打开新终端：

```bash
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

前端将运行在 http://localhost:5173

## 6. 访问系统

打开浏览器访问：http://localhost:5173

### 测试账号

**管理员账号（推荐）**
- 用户名: `admin`
- 密码: `admin123`

**驾驶员账号**
- 用户名: `driver`
- 密码: `driver123`

> 注意：首次使用前请先运行 `python backend/init_db.py` 初始化数据库并创建测试账号

### 默认摄像头说明
- 系统会自动创建一个默认设备：`本机默认摄像头`
- 设备类型：`usb`
- 视频源：`0`（电脑自带摄像头索引）
- 若你的机器有多个摄像头，可在“设备管理”里把 `source_url` 改成 `1`、`2` 等索引

## 7. 准备模型文件

### YOLOv8 模型
将训练好的 YOLOv8 权重文件放到：
```
ml/yolo/weights/best.pt
```

### ResNet18 模型
下载 State Farm 预训练模型并放到：
```
ml/resnet/weights/statefarm_resnet18.pth
```

## 8. 推理模块现状说明

后端已提供“推理任务后台管理器”能力，可通过 `/api/inference/start` 启动设备推理任务。

如事件 `extra_data` 出现：
```json
{"mode":"simulation","note":"模型不可用时的演示事件"}
```
说明当前未使用真实模型推理。请确认：
- `ml/yolo/weights/best.pt` 和 `ml/resnet/weights/statefarm_resnet18.pth` 文件存在
- `backend/.env` 中模型路径正确（支持相对项目根目录路径）
- 可选：将 `INFERENCE_MODE` 设置为 `yolo`，可在模型异常时直接报错而非回退模拟

当前可产出 4 类行为事件：
- `fatigue`
- `phone_use`
- `no_seatbelt`
- `smoking`

事件证据（截图/片段）说明：
- 真实推理模式下，事件会自动保存截图和前后片段到 `backend/storage/events/...`
- 接口返回的 `snapshot_url` / `video_url` 可直接被前端访问（默认映射为 `/media/...`）
- 若 MinIO 可用，会同步上传一份到对象存储；不可用时自动回退本地保存
- 在“历史事件 / 实时监控”的事件详情中，可使用时间轴拖拽和 `±5s / ±10s` 快进快退回放片段
- 证据保留采用手动清理：在“系统设置 -> 证据管理（手动）”中点击“执行手动清理”触发，不会自动清理

事件处置闭环说明：
- 事件支持 4 种处置状态：`pending`（待处理）、`confirmed`（已确认）、`false_alarm`（误报）、`ignored`（忽略）
- 历史事件页支持单条/批量处置，监控页事件详情支持一键处置
- 看板会展示待处理量、已处理率与误报率

推理链路说明：
- YOLO 直接类别映射（如 `phone/cigarette/fatigue/no_seatbelt` 等）会直接转为事件
- 会对 `driver_region` ROI 做 ResNet18（State Farm c0-c9）分类，当前用于辅助 `phone_use` 判定
- 对 `fatigue` 与 `no_seatbelt` 增加了轻量规则补偿（基于 `face/driver_region/seatbelt` 相关检测）
- `mock` 模式下会轮播 4 类事件，方便演示联调

可在 `backend/.env` 中配置：
- `INFERENCE_MODE=auto`（默认，优先 YOLO，失败回退 mock）
- `INFERENCE_MODE=yolo`（强制 YOLO，模型不可用会报错）
- `INFERENCE_MODE=mock`（仅模拟事件，适合演示联调）

## 常见问题

### 1. 数据库连接失败
检查 `backend/.env` 文件中的数据库配置是否正确

### 2. 前端无法连接后端
确保后端已启动，并检查 `frontend/vite.config.js` 中的代理配置

### 2.2 控制台出现 `AxiosError: timeout ... exceeded`
这通常不是前端代码错误，而是后端链路未就绪（API 未启动、MySQL 未启动或连接配置错误）。

按顺序检查：

```bash
# 1) 后端健康检查（应返回 {"status":"healthy"}）
curl http://localhost:8000/health

# 2) MySQL 连通性（应返回 1）
mysql -u root -p -e "SELECT 1;"

# 3) 后端配置文件
cat backend/.env
```

重点确认：
- `backend/.env` 中 `DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME` 与本机 MySQL 一致
- 后端确实在 `8000` 端口运行
- 前端开发服务运行在 `5173` 且代理目标为 `http://localhost:8000`

可使用“系统设置 -> 运行诊断”一键排查：
- `执行快速诊断`：检查数据库、模型文件、存储目录、任务管理器状态
- `含视频源探测`：额外检查启用设备的视频源是否可打开（RTSP/USB）

### 2.1 前端构建报 Rollup 可选依赖缺失
如果 `node_modules` 是从其他系统拷贝过来的（如 Windows -> Linux），请在当前系统重新执行：

```bash
cd frontend
npm install
```

### 3. 模型加载失败
确保模型文件路径正确，并且文件存在

### 4. 端口被占用
修改启动命令中的端口号：
- 后端：`--port 8001`
- 前端：修改 `vite.config.js` 中的 `server.port`

## API 文档

启动后端后，访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 项目结构

详见 `PROJECT_STRUCTURE.md`

## 开发规范

详见 `.kiro/steering/project-guidelines.md`
