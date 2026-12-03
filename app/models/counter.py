from sqlalchemy import Column, Integer
from app.core.database import Base

class MemberNumberCounter(Base):
    __tablename__ = "member_number_counters"
    year = Column(Integer, primary_key=True)
    last_number = Column(Integer, nullable=False, default=0)