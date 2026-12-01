from sqlalchemy.orm import Session
from app.models.admin import Admin

def get_by_username(db: Session, username: str) -> Admin | None:
    return db.query(Admin).filter(Admin.username == username).first()