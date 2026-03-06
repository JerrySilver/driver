# 项目架构说明

## 项目概述

危险驾驶行为识别系统 - 基于 YOLOv8 + ResNet18 的实时驾驶行为监控系统

## 技术栈

### 后端
- FastAPI - Web 框架
- SQLAlchemy - ORM
- MySQL - 数据库
- MinIO - 对象存储
- PyTorch - 深度学习框架
- Ultralytics YOLOv8 - 目标检测
- OpenCV - 图像处理

### 前端
- Vue 3 - 前端框架
- Vite - 构建工具
- Element Plus - UI 组件库
- Pinia - 状态管理
- Axios - HTTP 客户端

### 算法
- YOLOv8 - 检测 face, phone, cigarette, driver_region
- ResNet18 - State Farm 预训练模型（手机使用分类）
- 规则引擎 - 行为判定逻辑

## 目录结构

```
.
├── backend/                 # 后端代码
│   ├── app/
│   │   ├── api/            # API 路由
│   │   │   ├── auth.py     # 认证接口
│   │   │   ├── devices.py  # 设备管理
│   │   │   ├── events.py   # 事件查询
│   │   │   ├── inference.py # 推理任务
│   │   │   └── system.py   # 系统设置
│   │   ├── core/           # 核心配置
│   │   │   ├── config.py   # 配置管理
│   │   │   ├── database.py # 数据库连接
│   │   │   └── security.py # 安全认证
│   │   ├── models/         # 数据库模型
│   │   │   ├── user.py
│   │   │   ├── device.py
│   │   │   ├── event.py
│   │   │   └── system_setting.py
│   │   ├── schemas/        # Pydantic 模型
│   │   │   ├── base.py
│   │   │   ├── event.py
│   │   │   └── detection.py
│   │   ├── services/       # 业务服务
│   │   │   └── inference_manager.py
│   │   └── main.py         # 应用入口
│   └── requirements.txt    # Python 依赖
│
├── frontend/               # 前端代码
│   ├── src/
│   │   ├── api/           # API 调用
│   │   │   ├── request.js
│   │   │   ├── auth.js
│   │   │   ├── devices.js
│   │   │   └── events.js
│   │   ├── views/         # 页面组件
│   │   │   ├── Login.vue
│   │   │   ├── Layout.vue
│   │   │   ├── Dashboard.vue
│   │   │   ├── Monitor.vue
│   │   │   ├── Events.vue
│   │   │   ├── Devices.vue
│   │   │   └── Settings.vue
│   │   ├── stores/        # Pinia 状态
│   │   │   └── auth.js
│   │   ├── router/        # 路由配置
│   │   │   └── index.js
│   │   ├── App.vue
│   │   └── main.js
│   ├── index.html
│   ├── vite.config.js
│   └── package.json
│
├── ml/                    # 机器学习模块
│   ├── yolo/
│   │   └── weights/       # YOLOv8 权重
│   ├── resnet/
│   │   └── weights/       # ResNet18 权重
│   ├── inference/
│   │   └── pipeline.py    # 推理管道
│   └── rules/
│       └── engine.py      # 规则引擎
│
├── docs/                  # 文档
│   ├── API.md            # API 文档
│   ├── DATABASE.md       # 数据库设计
│   └── DEPLOYMENT.md     # 部署指南
│
├── .kiro/
│   └── steering/
│       └── project-guidelines.md  # 项目开发规范
│
├── .env.example          # 环境变量模板
├── .gitignore
└── README.md
```

## 核心功能模块

### 1. 用户认证模块
- JWT 认证
- 用户注册/登录
- 角色权限管理（admin/driver）

### 2. 设备管理模块
- 设备 CRUD
- 支持 RTSP/USB 视频源
- 设备状态监控

### 3. 推理任务模块
- 启动/停止推理任务
- 实时视频流处理
- 性能监控（FPS、延迟）

### 4. 事件管理模块
- 事件记录和查询
- 多条件筛选
- 统计分析

### 5. 算法推理链路
```
视频帧 → YOLOv8 检测 → ROI 裁剪 → ResNet18 分类 → 规则引擎 → 行为事件
```

### 6. 前端页面
- 登录页面
- 数据看板（统计图表）
- 实时监控（视频流 + 检测框）
- 历史事件查询
- 设备管理
- 系统设置

## 数据流

1. 视频流输入（RTSP/USB）
2. YOLOv8 检测关键目标
3. 裁剪 ROI 区域
4. ResNet18 分类（可选）
5. 规则引擎判定行为
6. 保存事件到数据库
7. 保存快照和视频片段到 MinIO
8. WebSocket 实时推送到前端
9. 前端展示和报警

## 开发优先级

### P0 - 最小闭环
- ✅ 项目结构搭建
- ⏳ YOLOv8 推理脚本
- ⏳ ResNet18 模型集成
- ⏳ 规则引擎实现
- ⏳ 基础 API 开发
- ⏳ 前端基础页面

### P1 - 算法工程化
- ⏳ 完整推理管道
- ⏳ 视频流处理
- ⏳ 性能优化

### P2 - 业务功能
- ⏳ WebSocket 推送
- ⏳ 文件存储
- ⏳ 视频片段保存

### P3 - 前端完善
- ⏳ 实时监控页面
- ⏳ 历史查询页面
- ⏳ 数据可视化

## 下一步工作

1. 实现 YOLOv8 检测脚本
2. 集成 ResNet18 预训练模型
3. 完善规则引擎逻辑
4. 实现视频流处理
5. 开发 WebSocket 推送
6. 完善前端监控页面

## 注意事项

- 优先使用 State Farm 预训练模型，无需训练
- YOLOv8 是核心，ResNet18 仅作辅助
- 重点是完整闭环，不是精度
- 保持代码简洁，便于答辩演示
