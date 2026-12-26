from sqlalchemy import Column, Integer, String, Boolean
from app.core.database import Base

class DkmGroup(Base):
    __tablename__ = "dkm_groups"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), unique=True, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True, server_default="true")