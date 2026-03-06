"""
简化的数据库初始化脚本
直接使用 SQL 创建测试用户
"""
import pymysql
from app.core.config import settings

def init_database():
    """初始化数据库"""
    try:
        # 连接数据库
        connection = pymysql.connect(
            host=settings.DB_HOST,
            port=settings.DB_PORT,
            user=settings.DB_USER,
            password=settings.DB_PASSWORD,
            database=settings.DB_NAME,
            charset='utf8mb4'
        )
        
        cursor = connection.cursor()
        
        print("创建数据库表...")
        
        # 创建用户表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) UNIQUE NOT NULL,
                email VARCHAR(100) UNIQUE,
                hashed_password VARCHAR(255) NOT NULL,
                full_name VARCHAR(100),
                role ENUM('admin', 'driver') DEFAULT 'driver',
                is_active TINYINT DEFAULT 1,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_username (username),
                INDEX idx_email (email)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        # 创建设备表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                device_type VARCHAR(20),
                source_url VARCHAR(255),
                location VARCHAR(200),
                description TEXT,
                is_active TINYINT DEFAULT 1,
                status VARCHAR(20) DEFAULT 'offline',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_status (status)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        # 创建行为事件表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS behavior_events (
                id INT AUTO_INCREMENT PRIMARY KEY,
                device_id INT NOT NULL,
                user_id INT,
                event_type VARCHAR(20) NOT NULL,
                confidence FLOAT NOT NULL,
                snapshot_url VARCHAR(500),
                video_url VARCHAR(500),
                extra_data JSON,
                disposition_status VARCHAR(20) NOT NULL DEFAULT 'pending',
                disposition_note TEXT,
                disposition_by INT,
                disposition_at DATETIME NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE CASCADE,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
                FOREIGN KEY (disposition_by) REFERENCES users(id) ON DELETE SET NULL,
                INDEX idx_device_id (device_id),
                INDEX idx_user_id (user_id),
                INDEX idx_event_type (event_type),
                INDEX idx_disposition_status (disposition_status),
                INDEX idx_disposition_by (disposition_by),
                INDEX idx_created_at (created_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        # 创建系统设置表
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS system_settings (
                id INT AUTO_INCREMENT PRIMARY KEY,
                `key` VARCHAR(100) UNIQUE NOT NULL,
                value TEXT,
                description VARCHAR(255),
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_key (`key`)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
        """)
        
        connection.commit()
        print("✓ 数据库表创建成功")
        
        # 使用 bcrypt 生成密码哈希
        from app.core.security import get_password_hash
        
        # 检查管理员账号是否存在
        cursor.execute("SELECT id FROM users WHERE username = 'admin'")
        if not cursor.fetchone():
            admin_hash = get_password_hash("admin123")
            cursor.execute("""
                INSERT INTO users (username, email, full_name, hashed_password, role, is_active)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, ("admin", "admin@example.com", "系统管理员", admin_hash, "admin", 1))
            connection.commit()
            print("✓ 创建管理员账号: admin / admin123")
        else:
            print("✓ 管理员账号已存在")
        
        # 检查驾驶员账号是否存在
        cursor.execute("SELECT id FROM users WHERE username = 'driver'")
        if not cursor.fetchone():
            driver_hash = get_password_hash("driver123")
            cursor.execute("""
                INSERT INTO users (username, email, full_name, hashed_password, role, is_active)
                VALUES (%s, %s, %s, %s, %s, %s)
            """, ("driver", "driver@example.com", "测试驾驶员", driver_hash, "driver", 1))
            connection.commit()
            print("✓ 创建驾驶员账号: driver / driver123")
        else:
            print("✓ 驾驶员账号已存在")
        
        # 创建默认本机摄像头设备（索引 0）
        cursor.execute("SELECT id FROM devices WHERE device_type = 'usb' AND source_url = '0' LIMIT 1")
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO devices (name, device_type, source_url, location, description, is_active, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, ("本机默认摄像头", "usb", "0", "本机设备", "电脑自带摄像头（索引 0）", 1, "offline"))
            connection.commit()
            print("✓ 创建默认本机摄像头设备（source=0）")
        else:
            print("✓ 默认本机摄像头设备已存在")
        
        print("\n数据库初始化完成！")
        print("\n可用的测试账号：")
        print("=" * 50)
        print("管理员账号:")
        print("  用户名: admin")
        print("  密码:   admin123")
        print("\n驾驶员账号:")
        print("  用户名: driver")
        print("  密码:   driver123")
        print("=" * 50)
        
        cursor.close()
        connection.close()
        
    except Exception as e:
        print(f"✗ 初始化失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    init_database()
