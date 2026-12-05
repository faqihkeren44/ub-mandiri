# tests/factories/user_factory.py
from app.models.user import User
from app.models.role import Role, Permission, user_roles, role_permissions
from app.core.security import hash_password, create_access_token

def create_user(db, username="test-user", password="StrongTestPassword123!"):
    user = User(
        username=username,
        hashed_password=hash_password(password),
    )
    db.add(user)
    db.flush()
    return user

def assign_role(db, user, role):
    db.execute(
        user_roles.insert().values(user_id=user.id, role_id=role.id)
    )

def grant_permission(db, role, permission):
    db.execute(
        role_permissions.insert().values(
            role_id=role.id,
            permission_id=permission.id,
        )
    )

def get_or_create_role(db, code, name=None):
    role = db.query(Role).filter(Role.code == code).first()
    if role is None:
        role = Role(code=code, name=name or code.title())
        db.add(role)
        db.flush()
    return role

def get_or_create_permission(db, code, name=None):
    permission = db.query(Permission).filter(Permission.code == code).first()
    if permission is None:
        permission = Permission(code=code, name=name or code)
        db.add(permission)
        db.flush()
    return permission

def make_auth_headers(user):
    token = create_access_token(subject=str(user.id))
    return {"Authorization": f"Bearer {token}"}