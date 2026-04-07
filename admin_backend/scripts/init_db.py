import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import engine, Base, SessionLocal
from app.models.user import User, UserRole
from app.models.api_key import APIKey
from app.models.chat_log import ChatLog
from app.models.knowledge_version import KnowledgeVersion
from app.utils.security import get_password_hash
from app.utils.logger import setup_logging

setup_logging()


def init_database():
    print("=" * 50)
    print("茶叶知识问答系统 - 管理后台数据库初始化")
    print("=" * 50)
    
    print("\n创建数据库表...")
    Base.metadata.create_all(bind=engine)
    print("✓ 数据库表创建完成")
    
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == "admin").first()
        if not admin:
            print("\n创建默认管理员账户...")
            admin = User(
                username="admin",
                password_hash=get_password_hash("admin123"),
                role=UserRole.ADMIN,
                is_active=True
            )
            db.add(admin)
            db.commit()
            print("✓ 管理员账户创建成功")
            print("  用户名: admin")
            print("  密码: admin123")
            print("  ⚠️ 请登录后立即修改密码！")
        else:
            print("\n管理员账户已存在，跳过创建")
        
        print("\n" + "=" * 50)
        print("数据库初始化完成！")
        print("=" * 50)
        
    except Exception as e:
        print(f"❌ 初始化失败: {e}")
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
