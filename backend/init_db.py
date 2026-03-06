"""
数据库初始化脚本
创建表结构和测试用户
"""
from app.core.database import engine, Base, SessionLocal
from app.models.user import User
from app.models.device import Device
from app.models.event import BehaviorEvent
from app.models.system_setting import SystemSetting
from app.core.security import get_password_hash

def init_database():
    """初始化数据库"""
    print("创建数据库表...")
    Base.metadata.create_all(bind=engine)
    print("✓ 数据库表创建成功")
    
    # 创建测试用户
    db = SessionLocal()
    try:
        # 检查是否已存在 admin 用户
        existing_user = db.query(User).filter(User.username == "admin").first()
        if not existing_user:
            admin_user = User(
                username="admin",
                email="admin@example.com",
                full_name="系统管理员",
                hashed_password=get_password_hash("admin123"),
                role="admin",
                is_active=1
            )
            db.add(admin_user)
            db.commit()
            print("✓ 创建管理员账号: admin / admin123")
        else:
            print("✓ 管理员账号已存在")
        
        # 创建测试驾驶员用户
        existing_driver = db.query(User).filter(User.username == "driver").first()
        if not existing_driver:
            driver_user = User(
                username="driver",
                email="driver@example.com",
                full_name="测试驾驶员",
                hashed_password=get_password_hash("driver123"),
                role="driver",
                is_active=1
            )
            db.add(driver_user)
            db.commit()
            print("✓ 创建驾驶员账号: driver / driver123")
        else:
            print("✓ 驾驶员账号已存在")
            
        # 创建默认本机摄像头设备（索引 0）
        existing_device = (
            db.query(Device)
            .filter(Device.device_type == "usb", Device.source_url == "0")
            .first()
        )
        if not existing_device:
            default_camera = Device(
                name="本机默认摄像头",
                device_type="usb",
                source_url="0",
                location="本机设备",
                description="电脑自带摄像头（索引 0）",
                is_active=1,
                status="offline"
            )
            db.add(default_camera)
            db.commit()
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
        
    except Exception as e:
        print(f"✗ 初始化失败: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    init_database()
