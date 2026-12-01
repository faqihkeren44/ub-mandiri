from sqlalchemy.orm import Session
from app.core.security import hash_password, verify_password
from app.models.member import Member
from app.repositories import member_repository
from app.schemas.member import MemberCreate

def register_member(db: Session, data: MemberCreate) -> Member:
    if member_repository.get_by_identity_number(db, data.identity_number):
        raise ValueError("Nomor identitas sudah terdaftar")
    member = Member(
        full_name=data.full_name,
        identity_number=data.identity_number,
        hashed_password=hash_password(data.password),
    )
    return member_repository.create(db, member)

def authenticate_member(db: Session, identity_number: str, password: str) -> Member:
    member = member_repository.get_by_identity_number(db, identity_number)
    if not member or not verify_password(password, member.hashed_password):
        raise ValueError("Nomor identitas atau password salah")
    return member