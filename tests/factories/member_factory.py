from uuid import uuid4
from app.models.enums import MemberStatus
from app.models.member import Member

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