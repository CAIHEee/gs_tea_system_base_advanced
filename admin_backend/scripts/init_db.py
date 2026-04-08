import os
import sys

from alembic import command
from alembic.config import Config

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from app.database import SessionLocal
from app.models.user import User, UserRole
from app.utils.security import get_password_hash
from app.utils.logger import setup_logging

setup_logging()


def get_alembic_config() -> Config:
    return Config(os.path.join(PROJECT_ROOT, "alembic.ini"))


def run_migrations() -> None:
    print("\nApplying database migrations...")
    command.upgrade(get_alembic_config(), "head")
    print("OK: migrations applied")


def ensure_admin_user() -> None:
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.username == "admin").first()
        if admin:
            print("\nAdmin account already exists, skipping seed")
            return

        print("\nCreating default admin account...")
        admin = User(
            username="admin",
            password_hash=get_password_hash("admin123"),
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        print("OK: admin account created")
        print("  username: admin")
        print("  password: admin123")
        print("  note: change this password immediately after first login")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def init_database() -> None:
    print("=" * 60)
    print("Tea Bot admin backend database bootstrap")
    print("=" * 60)
    run_migrations()
    ensure_admin_user()
    print("\n" + "=" * 60)
    print("Database bootstrap completed")
    print("=" * 60)


if __name__ == "__main__":
    init_database()
