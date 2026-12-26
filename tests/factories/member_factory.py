from uuid import uuid4
from app.models.enums import MemberStatus
from app.models.member import Member, DkmGroup

def _unique_identity_number() -> str:
    return f"{uuid4().int % (10**16):016d}"

def create_pending_member(db, user, **overrides):
    data = {
        "user_id": user.id,
        "status": MemberStatus.PENDING,
        "full_name": "Test Member",
        "identity_number": _unique_identity_number(),
    }
    data.update(overrides)

    member = Member(**data)
    db.add(member)
    db.flush()
    return member

def create_active_member(db, user, member_number='UB2026-001', **overrides):
    data = {
        'user_id': user.id,
        'status': MemberStatus.ACTIVE,
        'full_name': 'Test Active Member',
        'identity_number': _unique_identity_number(),
        'member_number': member_number,
    }
    data.update(overrides)

    member = Member(**data)
    db.add(member)
    db.flush()
    return member

def registration_payload(db, **overrides) -> dict:
    data = {
        "full_name": "Budi Santoso",
        "identity_number": _unique_identity_number(),
        "family_card_number": "3271000000000001",
        "birth_place": "Bogor",
        "birth_date": "1990-01-01",
        "spouse_name": "-",
        "occupation": "Karyawan Swasta",
        "dkm_group_id": db.query(DkmGroup).first().id,
        "address": "Jl. Contoh No. 1, Bogor",
        "phone_number": "081200000000",
        "password": "Password123",
        "consent": True,
    }
    data.update(overrides)
    return data