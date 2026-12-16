# app/services/audit_service.py
from app.repositories import audit_log_repository
from app.schemas.audit import AuditLogOut


def list_audit_logs(db, entity, entity_id, user_id, action, skip, limit):
    rows, total = audit_log_repository.list_logs(db, entity, entity_id, user_id, action, skip, limit)
    items = [
        AuditLogOut(
            id=log.id, user_id=log.user_id, actor_username=username, action=log.action,
            entity=log.entity, entity_id=log.entity_id, old_value=log.old_value,
            new_value=log.new_value, created_at=log.created_at,
        )
        for log, username in rows
    ]
    return items, total