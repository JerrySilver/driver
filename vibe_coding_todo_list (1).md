# vibe_coding_todo_list.md

> 项目：基于 YOLOv8 + ResNet18 的危险驾驶行为识别系统  
> 目标：落地一个可答辩、可演示、可部署的毕业设计系统  
> 当前策略：根据现有混淆矩阵结果，采用“YOLOv8 关键目标检测 +  局部状态分类 + 规则引擎行为判定 + 前后端业务闭环”的开发方案。

---

## 0. 项目最终目标

### 0.1 最终识别输出
系统最终输出 4 类危险行为事件：
- fatigue：疲劳驾驶
- phone_use：分心使用手机
- no_seatbelt：未系安全带
- smoking：抽烟驾驶

### 0.2 模型职责拆分
- YOLOv8：检测关键目标，不直接承担所有行为最终判定
- ResNet18： 二次检测
- Rule Engine：将检测结果和分类结果转成行为事件
- FastAPI：承载推理服务、业务接口、WebSocket 推送
- Vue + Element Plus：完成实时监控、报警、查询、看板、设置等前端界面
- MySQL ：存储结构化事件


---

## 1. 方案原则

### 1.1 不再坚持“所有行为都直接做目标检测”
原因：
- Phone 类漏检明显
- Seatbelt 类误检明显
- Drinking / Eating 类混淆高
- 直接将复杂行为等同为检测类别，不利于系统稳定性和论文落地

### 1.2 调整为三级识别架构
- 第一级：YOLOv8 检测稳定目标
- 第二级： ResNet18识别局部状态
- 第三级：规则引擎输出危险行为事件

### 1.3 开发重心
- 重心不是继续堆检测类别
- 而是把算法、前端、后端、存储、推送串成完整闭环

---

## 2. 推荐最终识别架构

## 2.1 YOLOv8 检测层
建议检测类别：
- face
- phone
- cigarette
- driver_region


说明：
- face：用于疲劳检测的前置定位
- phone：用于手机使用行为识别
- cigarette：用于抽烟识别
- driver_region：用于截取驾驶员上半身、胸前区域、行为上下文




## 2.3 行为判定层
将多个局部状态转为最终事件：
- 连续闭眼 / 低头 -> fatigue
- 持续持手机 + 注视手机 -> phone_use
- 胸前状态 seatbelt_off -> no_seatbelt
- cigarette + smoking_state -> smoking

---

## 3. 仓库目录建议

```text
repo/
  backend/
    app/
      api/
      core/
      models/
      schemas/
      services/
      ws/
      utils/
    tests/
    requirements.txt
  frontend/
    src/
      api/
      views/
      components/
      stores/
      router/
    package.json
  ml/
    datasets/
    yolo/
    mobilenet/
    inference/
    rules/
    scripts/
  deploy/
    docker/
    nginx/
    docker-compose.yml
  docs/
    api/
    diagrams/
    reports/
    thesis_assets/
  README.md
```

---

## 4. 里程碑开发清单

## M1. 跑通最小闭环（优先级最高）
目标：先做出一个能演示的 MVP

### T001. 初始化仓库与基础环境
- [ ] 创建 monorepo 目录结构
- [ ] 初始化 backend / frontend / ml / deploy / docs
- [ ] 配置 `.gitignore`
- [ ] 配置 `README.md`
- [ ] 建立 `.env.example`
- [ ] 明确 Python / Node / CUDA / Docker 版本

验收：
- 本地可以正常安装依赖并启动空项目

### T002. 明确系统配置项
- [ ] 定义后端 `.env`
- [ ] 定义前端 `.env`
- [ ] 定义模型路径、数据库、MinIO、JWT、摄像头源、阈值配置
- [ ] 输出配置说明文档

验收：
- 所有服务都通过环境变量读取关键配置

### T003. 完成 YOLOv8 基础推理脚本
- [ ] 加载训练好的 YOLOv8 权重
- [ ] 支持 image/video/rtsp 三种 source
- [ ] 输出 boxes、class、conf、frame
- [ ] 将检测结果封装为统一 JSON

验收：
- 对单张图和视频都能正常推理
- 能打印标准结构化结果

### T004. 完成 MobileNetV2 基础分类脚本
- [ ] 准备分类数据格式
- [ ] 完成 face_state 分类训练脚本
- [ ] 完成 seatbelt_state 分类训练脚本
- [ ] 支持读取 ROI 图片输出类别和置信度

验收：
- 对 ROI 图片能输出分类结果

### T005. 完成规则引擎 MVP
- [ ] 设计事件规则配置结构
- [ ] 实现 fatigue / phone_use / no_seatbelt / smoking 四类行为判定
- [ ] 增加时间窗口与连续帧去抖动
- [ ] 输出统一事件结构 event JSON

验收：
- 输入若干帧检测/分类结果，可稳定产出事件

---

## M2. 算法链路工程化
目标：把“检测 -> 分类 -> 事件”封装成服务

### T006. 统一推理数据结构
- [ ] 定义 DetectionResult
- [ ] 定义 ClassificationResult
- [ ] 定义 BehaviorEvent
- [ ] 定义 FrameMeta

验收：
- 所有算法模块通过统一 schema 交互

### T007. 封装 ROI 裁剪模块
- [ ] 根据 YOLO boxes 自动裁剪 face / chest / mouth / hand ROI
- [ ] 支持 padding 与边界保护
- [ ] 支持保存调试图

验收：
- 给一帧图像可输出多个 ROI 文件

### T008. 封装 inference_pipeline
- [ ] frame -> yolo_detect
- [ ] detection -> roi_crop
- [ ] roi -> mobilenet_classify
- [ ] classify + detect -> rule_engine
- [ ] 输出 event list

验收：
- 单帧完成完整推理链

### T009. 完成视频流推理循环
- [ ] OpenCV / FFmpeg 读取 RTSP / USB 流
- [ ] 控制抽帧频率
- [ ] 异常断流重连
- [ ] 帧缓存队列

验收：
- 视频流连续运行稳定

### T010. 推理性能监控
- [ ] 统计 FPS
- [ ] 统计单帧处理耗时
- [ ] 统计事件延迟
- [ ] 输出日志与控制台监控信息

验收：
- 可查看性能日志

---

## M3. 后端系统开发
目标：搭建毕业设计业务后端

### T011. FastAPI 项目初始化
- [ ] 初始化 FastAPI 项目结构
- [ ] 增加统一异常处理
- [ ] 增加日志中间件
- [ ] 增加跨域配置
- [ ] 增加健康检查接口

验收：
- `/health` 可正常返回

### T012. 用户认证模块
- [ ] 用户表设计
- [ ] 注册接口
- [ ] 登录接口
- [ ] JWT 鉴权中间件
- [ ] 角色区分：driver / admin

验收：
- 可登录并访问受保护接口

### T013. 设备管理模块
- [ ] 设备表设计
- [ ] 添加设备
- [ ] 编辑设备
- [ ] 删除设备
- [ ] 绑定 RTSP / USB 信息

验收：
- 可完成设备 CRUD

### T014. 推理任务服务化
- [ ] 启动设备推理任务
- [ ] 停止设备推理任务
- [ ] 查询设备推理状态
- [ ] 每个设备独立任务管理

验收：
- 可通过接口控制推理进程

### T015. 行为事件接口
- [ ] 事件列表分页接口
- [ ] 事件详情接口
- [ ] 条件筛选：时间/设备/行为/用户
- [ ] 导出 CSV（可选）

验收：
- 事件数据可查询可筛选

### T016. WebSocket 实时推送
- [ ] 建立连接
- [ ] 心跳保活
- [ ] 推送实时事件
- [ ] 推送设备状态

验收：
- 前端能实时收到事件消息

---

## M4. 数据存储与文件管理
目标：让系统真正可回溯、可查询、可答辩

### T017. MySQL 表设计
建议核心表：
- [ ] users
- [ ] roles
- [ ] devices
- [ ] behavior_events
- [ ] system_settings
- [ ] login_logs(optional)

验收：
- 数据表可支撑业务全链路

### T018. MinIO 文件存储接入
- [ ] 初始化 MinIO 客户端
- [ ] 上传快照
- [ ] 上传视频片段
- [ ] 生成访问 URL
- [ ] 生命周期策略配置

验收：
- 报警时可保存快照与短视频

### T019. 报警前后视频片段保存
- [ ] 缓冲视频帧队列
- [ ] 事件触发后保存前后 10 秒片段
- [ ] 片段命名规范
- [ ] 片段与事件表关联

验收：
- 每个事件都能查看对应视频片段

---

## M5. 前端系统开发
目标：做出能演示、能答辩的前端

### T020. 前端基础工程
- [ ] 初始化 Vue3 + Vite + Element Plus
- [ ] 配置 router
- [ ] 配置 pinia
- [ ] 配置 axios 请求封装
- [ ] 配置全局 layout

验收：
- 前端基础骨架可运行

### T021. 登录与权限页面
- [ ] 登录页
- [ ] 注册页
- [ ] 路由守卫
- [ ] 管理员 / 驾驶员菜单区分

验收：
- 登录后进入对应页面

### T022. 实时监控页面
- [ ] 视频流展示区域
- [ ] 检测框叠加显示
- [ ] 实时事件列表
- [ ] 设备切换
- [ ] 状态栏（FPS/在线状态）

验收：
- 可展示实时监控页面

### T023. 实时报警页面/组件
- [ ] 红色弹窗
- [ ] 声音提醒
- [ ] 事件高亮
- [ ] 点击跳转详情

验收：
- 事件触发时可即时提醒

### T024. 历史查询页面
- [ ] 列表分页
- [ ] 多条件筛选
- [ ] 时间范围选择
- [ ] 事件类型筛选
- [ ] 设备筛选

验收：
- 可检索历史行为事件

### T025. 事件详情页面
- [ ] 基本信息展示
- [ ] 快照图片展示
- [ ] 视频片段播放
- [ ] 原始推理结果 JSON（可折叠）

验收：
- 可完整查看单条事件

### T026. 数据看板页面
- [ ] 今日报警统计
- [ ] 事件类型饼图
- [ ] 趋势折线图
- [ ] 设备排名
- [ ] 驾驶员风险排行

验收：
- 图表展示正常

### T027. 系统设置页面
- [ ] 置信度阈值配置
- [ ] 疲劳判定阈值配置
- [ ] 事件持续帧数阈值配置
- [ ] 报警开关

验收：
- 设置可写入后端并生效

