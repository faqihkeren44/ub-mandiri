import os, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.admin import Admin

db = SessionLocal()
admin = Admin(username="admin", hashed_password=hash_password("admin123"))
db.add(admin)
db.commit()
print(f"Admin dibuat dengan id: {admin.id}")
db.close()

# Jalankan dengan perintah `python scripts/create_admin.py`