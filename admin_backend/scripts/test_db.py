import sys
sys.path.insert(0, 'e:/A_GS_project/tea_bot_AdvancedRAG/admin_backend')

from app.database import engine
from sqlalchemy import text

try:
    conn = engine.connect()
    result = conn.execute(text('SELECT id, username, role, is_active FROM users'))
    rows = result.fetchall()
    conn.close()
    
    print("Database connection successful!")
    print(f"Found {len(rows)} users:")
    for r in rows:
        print(f"  ID: {r[0]}, Username: {r[1]}, Role: {r[2]}, Active: {r[3]}")
except Exception as e:
    print(f"Error: {e}")
