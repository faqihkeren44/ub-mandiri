from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.core.security import hash_password, verify_password
from app.models.counter import MemberNumberCounter
from app.models.enums import MemberStatus
from app.models.member import Member
from app.models.role import Role, user_roles
from app.models.user import User
from app.repositories import audit_log_repository, member_repository
from app.schemas.member import MemberCreate
from app.core.exceptions import (
    DuplicateIdentityNumberError,
    DuplicateUsernameError,
    MemberNotFoundError,
    MemberAlreadyProcessedError,
)

def register_member(db: Session, data: MemberCreate) -> Member:
    if member_repository.get_by_identity_number(db, data.identity_number):
        raise DuplicateIdentityNumberError("Nomor identitas sudah terdaftar")
    username = getattr(data, "username", None) or data.identity_number
    if db.query(User).filter(User.username == username).first():
        raise DuplicateUsernameError("Username sudah terdaftar")

    try:
        user = User(username=username, hashed_password=hash_password(data.password))
        db.add(user)
        db.flush()

        role_anggota = db.query(Role).filter(Role.code == "ANGGOTA").first()
        if role_anggota is not None:
            db.execute(user_roles.insert().values(user_id=user.id, role_id=role_anggota.id))

        member = Member(
            user_id=user.id,
            full_name=data.full_name,
            identity_number=data.identity_number,
            status=MemberStatus.PENDING,
        )
        member = member_repository.create(db, member)
        audit_log_repository.create(
            db, user_id=user.id, action="REGISTER", entity="member", entity_id=member.id,
            new_value={"status": MemberStatus.PENDING.value},
        )
        db.commit()
        db.refresh(member)
        return member
    except Exception:
        db.rollback()
        raise

def authenticate_member(db: Session, identity_number: str, password: str) -> Member:
    member = member_repository.get_by_identity_number(db, identity_number)
    user = getattr(member, "user", None) if member else None
    password_hash = getattr(user, "hashed_password", None) if user else None
    if not member or not password_hash or not verify_password(password, password_hash):
        raise ValueError("Nomor identitas atau password salah")
    return member

def list_pending_members(db: Session) -> list[Member]:
    return member_repository.list_by_status(db, "PENDING")

def generate_member_number(db: Session) -> str:
    year = datetime.now(timezone.utc).year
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
        raise MemberNotFoundError("Anggota tidak ditemukan")
    if member.status != MemberStatus.PENDING:
        raise MemberAlreadyProcessedError("Anggota ini sudah diproses sebelumnya")

    old_status = member.status
    member.member_number = generate_member_number(db)
    member.status = MemberStatus.ACTIVE
    db.flush()

    audit_log_repository.create(
        db,
        user_id=actor_user_id,
        action="APPROVE",
        entity="member",
        entity_id=member.id,
        old_value={"status": old_status.value},
        new_value={"status": member.status.value, "member_number": member.member_number},
    )
    db.commit()
    db.refresh(member)
    return member

def reject_member(db: Session, member_id: int, actor_user_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if member is None or member.deleted_at is not None:
        raise MemberNotFoundError("Anggota tidak ditemukan")
    if member.status != MemberStatus.PENDING:
        raise MemberAlreadyProcessedError("Anggota ini sudah diproses sebelumnya")

    old_status = member.status
    try:
        member.status = MemberStatus.REJECTED
        db.flush()
        audit_log_repository.create(
            db, user_id=actor_user_id, action="REJECT",
            entity="member", entity_id=member.id,
            old_value={"status": old_status.value},
            new_value={"status": member.status.value},
        )
        db.commit()
        db.refresh(member)
        return member
    except Exception:
        db.rollback()
        raise

def soft_delete_member(db: Session, member_id: int, actor_user_id: int) -> Member:
    try:
        member = member_repository.get_by_id(db, member_id)   # sudah memfilter deleted_at IS NULL
        if member is None:
            raise MemberNotFoundError("Anggota tidak ditemukan")

        member.deleted_at = datetime.now(timezone.utc)
        db.flush()
        audit_log_repository.create(
            db, user_id=actor_user_id, action="SOFT_DELETE", entity="member", entity_id=member.id,
            old_value={"deleted_at": None},
            new_value={"deleted_at": member.deleted_at.isoformat(), "status": member.status.value},
        )
        db.commit()
        db.refresh(member)
        return member
    except Exception:
        db.rollback()
        raise

def get_own_profile(db: Session, actor_user_id: int) -> Member:
    member = member_repository.get_by_user_id(db, actor_user_id)
    if member is None:
        raise MemberNotFoundError("Profil anggota tidak ditemukan untuk akun ini")
    return member

def get_member_profile(db: Session, member_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if member is None or member.deleted_at is not None:
        raise MemberNotFoundError("Anggota tidak ditemukan")
    return member

def list_members(
    db: Session, skip: int = 0, limit: int = 20, search: str | None = None
) -> tuple[list[Member], int]:
    return member_repository.list_members(db, skip, limit, search)