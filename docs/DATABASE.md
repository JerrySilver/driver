# 数据库设计

## 表结构

### users (用户表)
- id: INT PRIMARY KEY
- username: VARCHAR(50) UNIQUE
- email: VARCHAR(100) UNIQUE
- hashed_password: VARCHAR(255)
- full_name: VARCHAR(100)
- role: ENUM('admin', 'driver')
- is_active: TINYINT
- created_at: DATETIME
- updated_at: DATETIME

### devices (设备表)
- id: INT PRIMARY KEY
- name: VARCHAR(100)
- device_type: VARCHAR(20) (rtsp/usb)
- source_url: VARCHAR(255)
- location: VARCHAR(200)
- description: TEXT
- is_active: TINYINT
- status: VARCHAR(20) (online/offline/error)
- created_at: DATETIME
- updated_at: DATETIME

### behavior_events (行为事件表)
- id: INT PRIMARY KEY
- device_id: INT FOREIGN KEY
- user_id: INT FOREIGN KEY
- event_type: VARCHAR(20) (fatigue/phone_use/no_seatbelt/smoking)
- confidence: FLOAT
- snapshot_url: VARCHAR(500)
- video_url: VARCHAR(500)
- metadata: JSON
- created_at: DATETIME

### system_settings (系统设置表)
- id: INT PRIMARY KEY
- key: VARCHAR(100) UNIQUE
- value: TEXT
- description: VARCHAR(255)
- created_at: DATETIME
- updated_at: DATETIME

## 初始化脚本

```sql
CREATE DATABASE IF NOT EXISTS driver_detection CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE driver_detection;

-- 创建表的 SQL 语句见上述结构
```
