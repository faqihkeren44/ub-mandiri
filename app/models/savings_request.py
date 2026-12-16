# app/models/savings_request.py
from sqlalchemy import Column, Integer, Numeric, DateTime, ForeignKey, String, CheckConstraint
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.sql import func
from app.core.database import Base
from app.models.enums import SavingsType, TransactionType, RequestStatus


class SavingsRequest(Base):
    __tablename__ = "savings_requests"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_savings_requests_amount_positive"),
    )

    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    savings_type = Column(SQLEnum(SavingsType, name="savings_type_enum"), nullable=False)
    transaction_type = Column(SQLEnum(TransactionType, name="transaction_type_enum"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    status = Column(SQLEnum(RequestStatus, name="request_status_enum"), nullable=False, default=RequestStatus.PENDING)

    requested_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    processed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    reject_reason = Column(String(255), nullable=True)
    savings_record_id = Column(Integer, ForeignKey("savings_records.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())