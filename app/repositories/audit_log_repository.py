from sqlalchemy.orm import Session
from app.models.audit_log import AuditLog
from app.models.user import User

def create(db: Session, user_id: int, action: str, entity: str, entity_id: int, old_value: dict = None, new_value: dict = None) -> AuditLog:
    log = AuditLog(user_id=user_id, action=action, entity=entity, entity_id=entity_id, old_value=old_value, new_value=new_value)
    db.add(log)
    return log

def list_logs(db: Session, entity: str | None = None, entity_id: int | None = None,
              user_id: int | None = None, action: str | None = None,
              skip: int = 0, limit: int = 20):
    query = db.query(AuditLog, User.username).join(User, User.id == AuditLog.user_id)
    if entity is not None:
        query = query.filter(AuditLog.entity == entity)
    if entity_id is not None:
        query = query.filter(AuditLog.entity_id == entity_id)
    if user_id is not None:
        query = query.filter(AuditLog.user_id == user_id)
    if action is not None:
        query = query.filter(AuditLog.action == action)
    total = query.count()
    rows = (query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
                 .offset(skip).limit(limit).all())
    return rows, total