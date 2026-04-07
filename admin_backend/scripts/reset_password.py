import sys
sys.path.insert(0, 'e:/A_GS_project/tea_bot_AdvancedRAG/admin_backend')

import bcrypt

password = "admin123"
password_bytes = password.encode('utf-8')
salt = bcrypt.gensalt()
hashed = bcrypt.hashpw(password_bytes, salt)
password_hash = hashed.decode('utf-8')

print(f"Password: {password}")
print(f"Hash: {password_hash}")

# Verify
result = bcrypt.checkpw(password.encode('utf-8'), password_hash.encode('utf-8'))
print(f"Verify: {result}")

# SQL to update
print(f"\nSQL to update admin password:")
print(f"UPDATE users SET password_hash = '{password_hash}' WHERE username = 'admin';")
