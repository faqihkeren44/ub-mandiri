from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey
from sqlalchemy.sql import func
from app.core.database import Base

class SavingsRecord(Base):
    __tablename__ = "savings_records"

    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    savings_type = Column(String(20), nullable=False)       # POKOK / WAJIB / SUKARELA
    transaction_type = Column(String(10), nullable=False)   # DEPOSIT / WITHDRAWAL
    amount = Column(Numeric(12, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())