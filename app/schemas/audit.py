# app/schemas/audit.py
from datetime import datetime
from pydantic import BaseModel


class AuditLogOut(BaseModel):
    id: int
    user_id: int
    actor_username: str
    action: str
    entity: str
    entity_id: int
    old_value: dict | None
    new_value: dict | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogOut]
    total: int
    skip: int
    limit: int