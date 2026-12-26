from sqlalchemy import Column, Integer, String, DateTime, Date, ForeignKey
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.sql import func
from app.core.database import Base
from app.models.enums import MemberStatus
from app.models.dkm_group import DkmGroup
from sqlalchemy.orm import relationship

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

    registration_code = Column(String(20), unique=True, nullable=True)
    family_card_number = Column(String(16), nullable=True)
    birth_place = Column(String(100), nullable=True)
    birth_date = Column(Date, nullable=True)
    spouse_name = Column(String(100), nullable=True)
    occupation = Column(String(100), nullable=True)
    dkm_group_id = Column(Integer, ForeignKey("dkm_groups.id"), nullable=True)
    address = Column(String(500), nullable=True)
    phone_number = Column(String(20), nullable=True)
    consented_at = Column(DateTime(timezone=True), nullable=True)

    dkm_group = relationship(DkmGroup)

    @property
    def dkm_group_name(self) -> str | None:
        return self.dkm_group.name if self.dkm_group else None