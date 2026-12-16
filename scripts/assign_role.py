# scripts/assign_role.py
import argparse
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.core.exceptions import AppError
from app.repositories import role_repository, user_repository
from app.services import role_service


def _resolve_actor(db, actor_username: str):
    actor = user_repository.get_by_username(db, actor_username)
    superadmin_role = role_repository.get_by_code(db, role_service.SUPERADMIN_CODE)
    is_superadmin = (
        actor is not None and superadmin_role is not None
        and role_repository.user_has_role(db, actor.id, superadmin_role.id)
    )
    if not is_superadmin:
        raise RuntimeError("--actor harus berupa username akun SUPERADMIN yang sudah ada")
    return actor


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Kelola role akun koperasi")
    sub = parser.add_subparsers(dest="command", required=True)

    for name in ("assign", "revoke"):
        p = sub.add_parser(name, help=f"{name} role")
        p.add_argument("--actor", required=True, help="username SUPERADMIN yang menjalankan perintah")
        p.add_argument("--username", required=True, help="username akun target (untuk anggota = nomor identitas)")
        p.add_argument("--role", required=True, help="kode role, mis. BENDAHARA")

    p = sub.add_parser("list", help="tampilkan role sebuah akun")
    p.add_argument("--username", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    db = SessionLocal()
    try:
        if args.command == "list":
            roles = role_service.list_user_roles(db, args.username)
            print(f"Role '{args.username}': {', '.join(roles) if roles else '(tidak ada)'}")
            return 0

        actor = _resolve_actor(db, args.actor)
        action = role_service.assign_role if args.command == "assign" else role_service.revoke_role
        roles = action(db, args.username, args.role.upper(), actor_user_id=actor.id)
        print(f"Berhasil. Role '{args.username}' sekarang: {', '.join(roles) if roles else '(tidak ada)'}")
        return 0
    except (AppError, RuntimeError) as exc:
        print(f"GAGAL: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())