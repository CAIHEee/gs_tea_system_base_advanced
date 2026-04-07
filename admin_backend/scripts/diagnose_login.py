import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlalchemy import text
from app.config import settings
from app.database import SessionLocal
from app.utils.security import verify_password


def mask_db_url(url: str) -> str:
    # mysql+pymysql://user:pass@host:port/db -> hide password
    if "@" not in url or "://" not in url:
        return url
    prefix, rest = url.split("://", 1)
    creds, tail = rest.split("@", 1)
    if ":" in creds:
        user, _ = creds.split(":", 1)
        return f"{prefix}://{user}:***@{tail}"
    return f"{prefix}://***@{tail}"


def main():
    username = os.getenv("CHECK_USERNAME", "admin")
    password = os.getenv("CHECK_PASSWORD", "admin123")

    print("=== Login Diagnose ===")
    print(f"cwd: {Path.cwd()}")
    print(f"env DEBUG: {os.getenv('DEBUG')}")
    print(f"settings.DEBUG: {settings.DEBUG}")
    print(f"DATABASE_URL: {mask_db_url(settings.DATABASE_URL)}")
    print(f"check username: {username}")

    db = SessionLocal()
    try:
        row = db.execute(
            text(
                """
                SELECT id, username, password_hash, role, is_active, deleted_at
                FROM users
                WHERE username = :username
                LIMIT 1
                """
            ),
            {"username": username},
        ).mappings().first()

        if not row:
            print("result: user not found")
            return

        stored_hash = row["password_hash"] or ""
        print(f"user id: {row['id']}")
        print(f"role: {row['role']}, is_active: {row['is_active']}, deleted_at: {row['deleted_at']}")
        print(f"hash length: {len(stored_hash)}")
        print(f"hash prefix: {stored_hash[:7]}")

        try:
            ok = verify_password(password, stored_hash)
            print(f"verify_password('{password}') => {ok}")
        except Exception as exc:
            print(f"verify_password error: {type(exc).__name__}: {exc}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
