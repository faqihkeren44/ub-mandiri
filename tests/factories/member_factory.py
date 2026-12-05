# tests/factories/member_factory.py
from app.models.member import Member
from app.models.enums import MemberStatus

def create_pending_member(db, user, **overrides):
    data = {
        "user_id": user.id,
        "status": MemberStatus.PENDING,
        "full_name": "Test Member",
        "identity_number": "1234567890123456",
    }
    data.update(overrides)

    member = Member(**data)
    db.add(member)
    db.flush()
    return member