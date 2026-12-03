# app/models/role.py
from sqlalchemy import Column, Integer, String, ForeignKey, Table
from app.core.database import Base

# Tabel pivot many-to-many ditulis pakai Table() polos (bukan class),
# karena tidak butuh kolom tambahan di luar dua foreign key-nya.
user_roles = Table(
    "user_roles", Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id"), primary_key=True),
    Column("role_id", Integer, ForeignKey("roles.id"), primary_key=True),
)

role_permissions = Table(
    "role_permissions", Base.metadata,
    Column("role_id", Integer, ForeignKey("roles.id"), primary_key=True),
    Column("permission_id", Integer, ForeignKey("permissions.id"), primary_key=True),
)

class Role(Base):
    __tablename__ = "roles"
    id = Column(Integer, primary_key=True)
    code = Column(String(30), unique=True, nullable=False)   # SUPERADMIN / ANGGOTA
    name = Column(String(100), nullable=False)

class Permission(Base):
    __tablename__ = "permissions"
    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True, nullable=False)   # mis. members.approve
    name = Column(String(100), nullable=False)