---
inclusion: auto
---

# 危险驾驶行为识别系统 - 开发规范

## 项目概述

基于 YOLOv8 + ResNet18 的危险驾驶行为识别系统，采用三级识别架构实现可答辩、可演示、可部署的毕业设计系统。

## 核心识别目标

系统最终输出 4 类危险行为事件：
- `fatigue` - 疲劳驾驶
- `phone_use` - 分心使用手机
- `no_seatbelt` - 未系安全带
- `smoking` - 抽烟驾驶

## 架构设计原则

### 三级识别架构
1. **第一级 - YOLOv8 检测层**：检测关键目标（face, phone, cigarette, driver_region）
2. **第二级 - ResNet18 分类层**：识别局部状态（面部状态、安全带状态等）
3. **第三级 - 规则引擎**：将检测和分类结果转换为危险行为事件

### 关键原则
- 不要将所有行为都直接做目标检测
- 重心是串通算法、前端、后端、存储、推送的完整闭环
- 优先完成 MVP 最小闭环，再逐步完善功能

## 技术栈规范

### 后端
- FastAPI 作为主框架
- MySQL 存储结构化事件
- MinIO 存储图片和视频片段
- WebSocket 实现实时推送
- JWT 用户认证

### 前端
- Vue3 + Vite + Element Plus
- Pinia 状态管理
- Axios 请求封装

### 算法
- YOLOv8 目标检测
- ResNet18 状态分类（基于 State Farm 数据集训练）
- 规则引擎行为判定
- 支持 image/video/rtsp 三种输入源

## ResNet18 分类模型详解

### State Farm 数据集类别
ResNet18 模型基于 State Farm Distracted Driver Detection 数据集训练，原始数据集包含 10 个类别：

- `c0`: safe driving（安全驾驶）
- `c1`: texting - right（右手发短信）
- `c2`: talking on the phone - right（右手打电话）
- `c3`: texting - left（左手发短信）
- `c4`: talking on the phone - left（左手打电话）
- `c5`: operating the radio（操作收音机）
- `c6`: drinking（喝水/饮料）
- `c7`: reaching behind（向后伸手）
- `c8`: hair and makeup（整理头发/化妆）
- `c9`: talking to passenger（与乘客交谈）

### 模型适配策略（简化方案）

**核心思路：直接使用 State Farm 预训练模型 + YOLOv8 + 规则引擎，无需二次训练**

根据项目需求，将 State Farm 的 10 类映射到我们的 4 类危险行为：

1. **疲劳驾驶 (fatigue)**
   - 主要依赖 YOLOv8 检测 face + 面部关键点
   - 规则引擎判断：连续闭眼、低头角度、打哈欠
   - 不使用 ResNet18（可选：如有面部状态数据可训练）

2. **手机使用 (phone_use)**
   - YOLOv8 检测 phone 目标（主要依据）
   - ResNet18 辅助：直接使用 State Farm 预训练模型
   - 映射类别：c1、c2、c3、c4 → phone_use
   - 规则：检测到 phone 或 ResNet18 输出 c1-c4 → phone_use

3. **未系安全带 (no_seatbelt)**
   - 主要依赖 YOLOv8 检测 driver_region 中的安全带特征
   - 可选方案 1：YOLOv8 直接检测 seatbelt 目标
   - 可选方案 2：使用 ResNet18 训练二分类器（需少量数据）
   - 建议：先用 YOLOv8，效果不好再考虑 ResNet18

4. **抽烟 (smoking)**
   - 主要依赖 YOLOv8 检测 cigarette 目标
   - ResNet18 可选：使用 State Farm 的 c6 (drinking) 类似逻辑
   - 规则：检测到 cigarette + 手部靠近嘴部 → smoking

### ResNet18 使用建议（最小化训练方案）

#### 方案 A：无需训练（推荐用于快速 MVP）

**直接使用 State Farm 预训练模型**
- 下载已训练好的 ResNet18 权重（在 State Farm 数据集上训练）
- 仅用于手机使用检测的辅助判断
- 输入：driver_region ROI
- 输出：10 类概率，取 c1-c4 的最大值作为 phone_use 置信度

```python
# 伪代码示例
import torch
model = torch.load('resnet18_statefarm.pth')
output = model(driver_roi)
phone_confidence = max(output[1:5])  # c1-c4
if phone_confidence > 0.7:
    return "phone_use"
```

**优点**：
- 无需收集数据和训练
- 快速验证系统可行性
- State Farm 模型在手机检测上表现优秀

**缺点**：
- 无法检测疲劳和安全带
- 需要完全依赖 YOLOv8

#### 方案 B：最小化训练（仅在必要时）

**只训练安全带分类器**（如果 YOLOv8 检测效果不好）
- 收集 500-1000 张安全带数据（系/未系）
- 使用 ResNet18 预训练权重微调
- 训练时间：1-2 小时（GPU）

```python
# 微调代码示例
model = models.resnet18(pretrained=True)
model.fc = nn.Linear(512, 2)  # 二分类：on/off
# 冻结前面层，只训练最后几层
for param in model.parameters():
    param.requires_grad = False
for param in model.fc.parameters():
    param.requires_grad = True
```

**数据需求**：
- 安全带系好：500 张
- 安全带未系：500 张
- 可从网络爬取或自己拍摄

#### 方案 C：完整训练（时间充裕时）

训练 3 个专用分类器（面部状态、安全带、手机姿态）
- 需要大量数据收集和标注
- 训练时间：数天到数周
- 不推荐用于毕业设计 MVP 阶段

## 目录结构规范

```
repo/
  backend/        # FastAPI 后端
    app/
      api/        # 路由接口
      core/       # 核心配置
      models/     # 数据库模型
      schemas/    # Pydantic schemas
      services/   # 业务逻辑
      ws/         # WebSocket
      utils/      # 工具函数
  frontend/       # Vue3 前端
    src/
      api/        # API 调用
      views/      # 页面组件
      components/ # 通用组件
      stores/     # Pinia stores
      router/     # 路由配置
  ml/            # 机器学习模块
    datasets/    # 数据集
      state_farm/      # State Farm 原始数据
      face_state/      # 面部状态数据
      seatbelt_state/  # 安全带状态数据
      smoking_state/   # 抽烟状态数据
    yolo/        # YOLOv8 相关
      weights/   # 训练好的权重
      train.py   # 训练脚本
      detect.py  # 检测脚本
    resnet/      # ResNet18 相关
      weights/   # 各分类器权重
        face_state.pth
        seatbelt_state.pth
        phone_use.pth
      train.py   # 训练脚本
      classify.py # 分类脚本
    inference/   # 推理脚本
      pipeline.py      # 完整推理链
      roi_crop.py      # ROI 裁剪
      video_stream.py  # 视频流处理
    rules/       # 规则引擎
      engine.py        # 规则引擎核心
      config.yaml      # 规则配置
  deploy/        # 部署配置
  docs/          # 文档
```

## 开发规范

### 配置管理
- 所有服务通过环境变量读取关键配置
- 提供 `.env.example` 模板
- 配置项包括：模型路径、数据库、MinIO、JWT、摄像头源、阈值配置

### 数据结构统一
定义统一的数据结构：
- `DetectionResult` - 检测结果
- `ClassificationResult` - 分类结果
- `BehaviorEvent` - 行为事件
- `FrameMeta` - 帧元数据

### 推理链路
```
frame -> yolo_detect -> roi_crop -> resnet_classify -> rule_engine -> event
```

### 性能监控
- 统计 FPS
- 统计单帧处理耗时
- 统计事件延迟
- 输出日志与控制台监控信息

### 视频流处理
- 支持 RTSP / USB 流
- 控制抽帧频率
- 异常断流重连
- 帧缓存队列

### 报警机制
- 缓冲视频帧队列
- 事件触发后保存前后 10 秒片段
- 片段与事件表关联
- 生成快照图片

## 数据库设计

核心表：
- `users` - 用户表
- `roles` - 角色表
- `devices` - 设备表
- `behavior_events` - 行为事件表
- `system_settings` - 系统设置表

## API 设计规范

### 认证模块
- 注册接口
- 登录接口
- JWT 鉴权中间件
- 角色区分：driver / admin

### 设备管理
- 设备 CRUD
- 绑定 RTSP / USB 信息

### 推理任务
- 启动/停止设备推理任务
- 查询设备推理状态
- 每个设备独立任务管理

### 事件查询
- 事件列表分页接口
- 条件筛选：时间/设备/行为/用户
- 事件详情接口

### WebSocket
- 建立连接与心跳保活
- 推送实时事件
- 推送设备状态

## 前端页面规范

### 必需页面
1. 登录/注册页面
2. 实时监控页面（视频流、检测框、实时事件）
3. 实时报警组件（红色弹窗、声音提醒）
4. 历史查询页面（分页、多条件筛选）
5. 事件详情页面（快照、视频片段、原始数据）
6. 数据看板页面（统计图表）
7. 系统设置页面（阈值配置）

### UI 规范
- 使用 Element Plus 组件库
- 统一 layout 布局
- 路由守卫控制权限
- 管理员/驾驶员菜单区分

## 开发优先级

### P0 - 最小闭环（优先完成）
1. 初始化仓库与基础环境
2. 完成 YOLOv8 基础推理脚本（检测 face, phone, cigarette, driver_region）
3. 下载 State Farm 预训练 ResNet18 模型（直接使用，无需训练）
4. 完成规则引擎 MVP（整合 YOLOv8 + ResNet18 结果）
5. 搭建 FastAPI 基础框架
6. 搭建 Vue3 前端基础框架

### P1 - 算法工程化
1. 统一推理数据结构
2. 封装 ROI 裁剪模块
3. 封装 inference_pipeline（YOLOv8 → ROI → ResNet18 → 规则引擎）
4. 完成视频流推理循环
5. 推理性能监控
6. （可选）如 YOLOv8 安全带检测效果差，训练安全带分类器

### P2 - 业务功能
1. 用户认证模块
2. 设备管理模块
3. 推理任务服务化
4. 行为事件接口
5. WebSocket 实时推送
6. 数据存储与文件管理

### P3 - 前端完善
1. 实时监控页面
2. 历史查询页面
3. 数据看板页面
4. 系统设置页面

## 注意事项

- **优先使用预训练模型**：State Farm ResNet18 可直接使用，无需训练
- **YOLOv8 是核心**：大部分检测依赖 YOLOv8，ResNet18 仅作辅助
- **按需训练**：只有在 YOLOv8 效果不好时才考虑训练 ResNet18
- 不要过度追求检测精度，重点是完整闭环
- 每个模块完成后立即验收测试
- 保持代码结构清晰，便于答辩演示
- 所有配置项可通过前端界面调整
- 确保系统可独立部署运行
- 准备好演示数据和测试视频
- 模型推理速度优先于精度（实时性要求）
- 建议使用 PyTorch 框架，便于模型加载和部署

## 推荐开发路径

1. **第一阶段**：YOLOv8 + 规则引擎（无 ResNet18）
   - 验证 YOLOv8 能否满足基本需求
   - 如果可以，直接进入业务开发

2. **第二阶段**：引入 State Farm 预训练 ResNet18
   - 仅用于手机检测的辅助判断
   - 提升手机使用行为的识别准确率

3. **第三阶段**：按需训练（可选）
   - 如果安全带检测效果差，训练安全带分类器
   - 数据量要求低（500-1000 张即可）

## 参考资源

- [State Farm Distracted Driver Detection Dataset](https://www.kaggle.com/c/state-farm-distracted-driver-detection) - 包含 22.4k 张驾驶员行为图像
- [PyTorch ResNet18 预训练模型](https://pytorch.org/vision/stable/models.html) - 可直接使用的预训练权重
- 类似项目参考：使用 ResNet18 在 State Farm 数据集上可达到 99.7% 验证准确率
- 建议在 Kaggle 或 GitHub 搜索 "State Farm ResNet18" 下载已训练好的权重
