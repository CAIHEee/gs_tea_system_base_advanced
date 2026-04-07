import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import text
from app.database import SessionLocal
from app.utils.security import get_password_hash


def main():
    username = os.getenv("RESET_USERNAME", "admin")
    new_password = os.getenv("RESET_PASSWORD", "admin123")

    new_hash = get_password_hash(new_password)

    db = SessionLocal()
    try:
        row = db.execute(
            text("SELECT id FROM users WHERE username = :username LIMIT 1"),
            {"username": username},
        ).fetchone()

        if row:
            db.execute(
                text(
                    """
                    UPDATE users
                    SET password_hash = :password_hash,
                        is_active = 1,
                        deleted_at = NULL
                    WHERE username = :username
                    """
                ),
                {"password_hash": new_hash, "username": username},
            )
            action = "updated"
        else:
            db.execute(
                text(
                    """
                    INSERT INTO users (username, password_hash, role, is_active)
                    VALUES (:username, :password_hash, 'admin', 1)
                    """
                ),
                {"username": username, "password_hash": new_hash},
            )
            action = "inserted"

        db.commit()
        print(f"admin user {action}: {username}")
        print(f"new password: {new_password}")
    except Exception as exc:
        db.rollback()
        print(f"reset failed: {type(exc).__name__}: {exc}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
