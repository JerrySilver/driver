# API 文档

## 鉴权说明

- 除 `POST /api/auth/register`、`POST /api/auth/login` 外，其他接口都需要 `Authorization: Bearer <token>`
- 管理员接口：设备管理、推理任务控制（start/stop）、系统设置
- 普通登录用户可访问：`GET /api/auth/me`、事件查询接口

## 认证接口

### POST /api/auth/register
用户注册

### POST /api/auth/login
用户登录

### GET /api/auth/me
获取当前用户信息

## 设备管理

### GET /api/devices/
获取设备列表

### POST /api/devices/
创建设备

### GET /api/devices/{device_id}
获取设备详情

### PUT /api/devices/{device_id}
更新设备

### DELETE /api/devices/{device_id}
删除设备

> 需要管理员权限

## 事件查询

### GET /api/events/
查询事件列表（支持分页和筛选）

### GET /api/events/{event_id}
获取事件详情

### GET /api/events/statistics/summary
获取事件统计

### GET /api/events/statistics/trend?period=today|week|month
获取趋势统计数据（labels + series）

> 需要登录

## 推理任务

### POST /api/inference/start
启动推理任务

### POST /api/inference/stop
停止推理任务

### GET /api/inference/status/{device_id}
获取推理任务状态

### GET /api/inference/tasks
列出所有推理任务

> `start/stop` 需要管理员权限，`status/tasks` 只需登录
> 任务状态字段包含：`status/fps/total_frames/events_detected/mode/last_error`

### GET /api/inference/stream/{device_id}?token=<JWT>
设备画面预览流（MJPEG），用于监控页实时画面展示。
- 支持 `Authorization: Bearer <token>` 或 query `token`
- 返回 `multipart/x-mixed-replace; boundary=frame`

## WebSocket 实时推送

### GET /ws/events?token=<JWT>&device_id=<可选设备ID>
建立实时连接，服务端会推送以下消息：
- `task_snapshot`：当前任务快照（连接成功后发送）
- `task_status`：任务状态变化（运行状态/FPS/帧数/事件数）
- `behavior_event`：新行为事件
- `ping`：服务端心跳（客户端需回 `pong`）
- `subscribed`：订阅设备切换确认

客户端可主动发送：
- `{"type":"ping"}`：心跳保活
- `{"type":"subscribe","device_id":1}`：切换订阅设备

## 系统设置

### GET /api/system/settings
获取所有系统设置

### GET /api/system/settings/{key}
获取单个设置

### POST /api/system/settings
更新或创建设置

> 需要管理员权限

### GET /api/system/diagnostics?include_device_probe=false&probe_limit=5
系统诊断接口（管理员）：
- 检查数据库连接、模型文件存在性、本地证据目录可写性
- 检查推理任务管理器与 WebSocket 管理器初始化状态
- 可选探测启用设备的视频源连通性（`include_device_probe=true`）

返回核心字段：
- `overall_status`：`ok | degraded | error`
- `checks`：各检查项状态与说明
- `device_probes`：视频源探测结果（仅在开启探测时返回）
