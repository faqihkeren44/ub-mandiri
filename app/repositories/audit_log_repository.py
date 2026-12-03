from sqlalchemy.orm import Session
from app.models.audit_log import AuditLog

def create(db: Session, user_id: int, action: str, entity: str, entity_id: int, old_value: dict = None, new_value: dict = None) -> AuditLog:
    log = AuditLog(user_id=user_id, action=action, entity=entity, entity_id=entity_id, old_value=old_value, new_value=new_value)
    db.add(log)
    return log