from sqlalchemy import Column, Integer, String, DateTime,ForeignKey
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.sql import func
from app.core.database import Base
from app.models.enums import MemberStatus

class Member(Base):
    __tablename__ = "members"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    member_number = Column(String(20), unique=True, nullable=True)
    full_name = Column(String(100), nullable=False)
    identity_number = Column(String(20), unique=True, nullable=False)
    status = Column(
        SQLEnum(MemberStatus, name="member_status_enum"),
        nullable=False, 
        default=MemberStatus.PENDING
    )
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    deleted_at = Column(DateTime(timezone=True), nullable=True)