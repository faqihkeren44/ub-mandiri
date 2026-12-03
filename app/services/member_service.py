from sqlalchemy.orm import Session
from sqlalchemy import select
from app.core.security import hash_password, verify_password
from app.models.member import Member, MemberStatus
from app.models.counter import MemberNumberCounter
from app.repositories import member_repository, audit_log_repository
from app.schemas.member import MemberCreate
from datetime import datetime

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

def list_pending_members(db: Session) -> list[Member]:
    return member_repository.list_by_status(db, "PENDING")

def generate_member_number(db: Session) -> str:
    year = datetime.utcnow().year
    counter = db.execute(
        select(MemberNumberCounter).where(MemberNumberCounter.year == year).with_for_update()
    ).scalar_one_or_none()
    if counter is None:
        counter = MemberNumberCounter(year=year, last_number=0)
        db.add(counter)
        db.flush()
    counter.last_number += 1
    return f"UB{year}-{counter.last_number:03d}"

def approve_member(db: Session, member_id: int, actor_user_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if not member:
        raise ValueError("Anggota tidak ditemukan")
    if member.status != MemberStatus.PENDING:
        raise ValueError("Anggota ini sudah diproses sebelumnya")

    old_status = member.status
    member.member_number = generate_member_number(db)
    member.status = MemberStatus.ACTIVE
    db.flush()

    audit_log_repository.create(
        db, user_id=actor_user_id, action="APPROVE", entity="member", entity_id=member.id,
        old_value={"status": old_status.value},
        new_value={"status": member.status.value, "member_number": member.member_number},
    )
    db.commit()
    db.refresh(member)
    return member

def reject_member(db: Session, member_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if not member:
        raise ValueError("Anggota tidak ditemukan")
    if member.status != "PENDING":
        raise ValueError("Anggota ini sudah diproses sebelumnya")
    member.status = "REJECTED"
    db.commit()
    db.refresh(member)
    return member