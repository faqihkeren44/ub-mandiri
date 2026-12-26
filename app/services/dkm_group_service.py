# app/services/dkm_group_service.py
from app.repositories import dkm_group_repository

def list_active(db):
    return dkm_group_repository.list_active(db)