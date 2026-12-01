from sqlalchemy import Column, Integer, Numeric, DateTime, ForeignKey
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.sql import func
from app.core.database import Base
from app.models.enums import SavingsType, TransactionType

class SavingsRecord(Base):
    __tablename__ = "savings_records"

    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    savings_type = Column(SQLEnum(SavingsType, name="savings_type_enum"), nullable=False)
    transaction_type = Column(SQLEnum(TransactionType, name="transaction_type_enum"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())