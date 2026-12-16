# app/routers/audit.py
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_permission
from app.schemas.audit import AuditLogListResponse
from app.services import audit_service

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=AuditLogListResponse)
def list_audit_logs(
    entity: str | None = None,
    entity_id: int | None = None,
    user_id: int | None = None,
    action: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("audit.view")),
):
    items, total = audit_service.list_audit_logs(db, entity, entity_id, user_id, action, skip, limit)
    return AuditLogListResponse(items=items, total=total, skip=skip, limit=limit)