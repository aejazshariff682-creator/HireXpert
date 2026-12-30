from getpass import getpass

from app.database import db
from app.security import hash_password

email = input("Admin email: ").strip().lower()
password = getpass("Password (8+ characters): ")
if len(password) < 8:
    raise SystemExit("Password too short")
db.users.update_one(
    {"email": email},
    {"$set": {"name": "Admin", "password": hash_password(password), "role": "admin"}},
    upsert=True)
print("Admin ready")
