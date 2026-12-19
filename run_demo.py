"""
run_demo.py — Jalankan demo Koperasi UB sepenuhnya otomatis, lengkap dengan
kepengurusan (Ketua, Sekretaris, Bendahara, Pengawas) dan beberapa Anggota.

Alur:
  1. Buat container PostgreSQL sementara (tanpa volume -> data hilang total saat dihapus).
  2. alembic upgrade head (termasuk seed role/permission dari semua fase RBAC).
  3. Buat SUPERADMIN + seluruh akun kepengurusan & anggota demo, lengkap dengan
     role jabatan masing-masing (mengikuti matriks Fase 5.2) — semua lewat
     service layer yang sama (register_member/approve_member/assign_role),
     BUKAN lewat INSERT manual ke database.
  4. Verifikasi migration RBAC dasar (savings.view_own untuk ANGGOTA).
  5. Jalankan server gabungan (server.py / ASGI mount) di port 8000.
  6. Ctrl+C -> matikan server, hentikan & hapus container database.
     Karena container tanpa volume, SELURUH data (termasuk semua akun di
     bawah) hilang permanen. Tidak ada file yang perlu diedit/dihapus manual.

Jalankan dari root proyek: python run_demo.py
Prasyarat: venv aktif, requirements.txt gabungan (app/ + frontend/) sudah ter-install,
Docker Desktop menyala, migration Fase 5.2 (seed role jabatan) sudah ada di riwayat Alembic.
"""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

CONTAINER_NAME = "koperasi-demo-db"
DB_NAME = "koperasi_demo"
DB_USER = "koperasi_demo"
DB_PASSWORD = "demo_only_password"
DB_PORT = "55433"
DATABASE_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@localhost:{DB_PORT}/{DB_NAME}"
API_URL = "http://127.0.0.1:8000/api"

# Kredensial demo — HANYA untuk database sekali-pakai tanpa volume ini.
# Jangan pernah dipakai sebagai pola untuk database dev/produksi.
DEMO_SUPERADMIN_USERNAME = "admin"
DEMO_PASSWORD = "DemoPassword123!"  # dipakai sama untuk semua akun demo, demi kesederhanaan

# Roster kepengurusan + anggota demo.
# identity_number juga dipakai sebagai username (lihat app/services/member_service.py:
# "username = getattr(data, 'username', None) or data.identity_number").
# role_code=None berarti akun ini anggota biasa, tanpa role jabatan tambahan
# (role ANGGOTA sudah otomatis didapat lewat alur register_member).
DEMO_ROSTER = [
    {"full_name": "Ismail Jayaperkasa", "identity_number": "UB2018-001", "role_code": "KETUA_PENGURUS"},
    {"full_name": "Rizaldi Muflih", "identity_number": "UB2018-002", "role_code": "SEKRETARIS"},
    {"full_name": "Adhi Prayudi Maulana", "identity_number": "UB2018-003", "role_code": "BENDAHARA"},
    {"full_name": "Pradipta Oktarian", "identity_number": "UB2018-004", "role_code": "BENDAHARA"},
    {"full_name": "Riwan Taufid", "identity_number": "UB2018-005", "role_code": "PENGAWAS"},
    {"full_name": "Gelar Setya Budi", "identity_number": "UB2018-006", "role_code": "PENGAWAS"},
    {"full_name": "Asep Ahmad Subagio", "identity_number": "UB2018-007", "role_code": "PENGAWAS"},
    {"full_name": "Siti Rahmawati", "identity_number": "UB2018-008", "role_code": None},
    {"full_name": "Budi Santoso", "identity_number": "UB2018-009", "role_code": None},
]


def run_cmd(cmd, env=None, check=True, capture=False):
    print(f"> {' '.join(cmd)}")
    return subprocess.run(
        cmd,
        cwd=BASE_DIR,
        env=env,
        check=check,
        text=True,
        capture_output=capture,
    )


def run_with_retry(cmd, env=None, attempts=3, delay_seconds=3, label="perintah"):
    """
    Jalankan subprocess dengan retry. Dipakai khusus untuk langkah yang
    tersambung ke database container -- sebagai lapisan pengaman kedua
    di luar wait_for_postgres_ready(), untuk kasus race condition lain
    yang tidak tertangkap oleh pembacaan log (misal delay jaringan Docker
    Desktop di Windows).
    """
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            return run_cmd(cmd, env=env)
        except subprocess.CalledProcessError as exc:
            last_error = exc
            if attempt < attempts:
                print(f"Percobaan {attempt}/{attempts} untuk {label} gagal, mencoba lagi dalam {delay_seconds}s...")
                time.sleep(delay_seconds)
            else:
                print(f"Seluruh {attempts} percobaan untuk {label} gagal.")
    raise last_error


def wait_for_postgres_ready(timeout=60):
    """
    Menunggu Postgres BENAR-BENAR siap, bukan cuma "port terbuka sesaat".

    Kenapa tidak cukup pg_isready saja: image resmi postgres (termasuk -alpine)
    melakukan DUA siklus start saat container pertama kali dibuat -- start
    pertama untuk initdb lalu server berhenti sendiri, start kedua yang benar-benar
    permanen. pg_isready bisa menangkap jendela singkat di siklus pertama sebagai
    "siap", padahal sedetik kemudian server itu mati untuk restart. Koneksi yang
    dilakukan tepat di jendela mati itu gagal dengan
    "server closed the connection unexpectedly" -- persis error yang terjadi.

    Solusi yang robust: baca log container, tunggu pesan baku Postgres
    "database system is ready to accept connections" muncul DUA KALI
    (sekali untuk initdb, sekali untuk start permanen).
    """
    print("Menunggu PostgreSQL benar-benar siap (menunggu siklus restart initdb selesai)...")
    start = time.time()
    ready_marker = "database system is ready to accept connections"

    while time.time() - start < timeout:
        logs = subprocess.run(
            ["docker", "logs", CONTAINER_NAME],
            capture_output=True,
            text=True,
        )
        combined_log = (logs.stdout or "") + (logs.stderr or "")
        occurrences = combined_log.count(ready_marker)

        if occurrences >= 2:
            # Beri jeda singkat tambahan setelah marker kedua -- Postgres kadang
            # masih menyelesaikan housekeeping internal sepersekian detik setelah
            # baris log itu dicetak.
            time.sleep(1.5)
            print("PostgreSQL siap (siklus initdb + start permanen selesai)!")
            return

        time.sleep(1)

    raise TimeoutError(
        f"PostgreSQL tidak menyelesaikan siklus start dalam {timeout} detik. "
        f"Cek 'docker logs {CONTAINER_NAME}' secara manual."
    )


# --- Isi skrip seeding yang dijalankan sebagai proses Python TERPISAH ---
# PENTING: memakai penanda __PLACEHOLDER__ + str.replace(), BUKAN .format().
# Alasan: isi template ini sendiri adalah kode Python yang sarat f-string dan
# dict literal (banyak kurung kurawal literal). .format() akan menganggap
# SEMUA kurung kurawal sebagai placeholder kecuali di-escape jadi {{ }} satu
# per satu -- gampang salah hitung. str.replace() pada penanda unik tidak
# punya masalah ini sama sekali.
_SEED_SCRIPT_TEMPLATE = '''
import sys
from app.core.database import SessionLocal
from app.schemas.member import MemberCreate
from app.services import member_service, role_service
from scripts.seed_superadmin import create_superadmin

SUPERADMIN_USERNAME = "__SUPERADMIN_USERNAME__"
DEMO_PASSWORD = "__DEMO_PASSWORD__"
ROSTER = __ROSTER__

db = SessionLocal()
try:
    superadmin = create_superadmin(
        db, SUPERADMIN_USERNAME, DEMO_PASSWORD, DEMO_PASSWORD,
    )
    print(f"SUPERADMIN dibuat -> username={superadmin.username} user_id={superadmin.id}")

    hasil = []
    for entry in ROSTER:
        data = MemberCreate(
            full_name=entry["full_name"],
            identity_number=entry["identity_number"],
            password=DEMO_PASSWORD,
        )
        member = member_service.register_member(db, data)
        member = member_service.approve_member(db, member.id, actor_user_id=superadmin.id)

        if entry["role_code"]:
            role_service.assign_role(
                db, entry["identity_number"], entry["role_code"], actor_user_id=superadmin.id,
            )

        hasil.append((entry["full_name"], entry["identity_number"],
                       entry["role_code"] or "ANGGOTA", member.member_number))

    print("\\n=== Akun Demo Dibuat ===")
    print(f"{'Nama':<28}{'Username':<14}{'Role':<18}{'No. Anggota'}")
    for nama, username, role, nomor in hasil:
        print(f"{nama:<28}{username:<14}{role:<18}{nomor}")
except Exception:
    db.rollback()
    raise
finally:
    db.close()
'''


def seed_demo_data(env):
    """
    Membuat SUPERADMIN + seluruh roster kepengurusan/anggota demo lewat
    service layer yang sama persis dipakai API (register_member, approve_member,
    role_service.assign_role) — bukan INSERT manual. Dijalankan sebagai file
    sementara di BASE_DIR (supaya "import app" bekerja), lalu dihapus sendiri
    oleh fungsi ini begitu selesai — kamu tidak perlu membersihkannya.
    """
    print("Membuat SUPERADMIN, kepengurusan, dan anggota demo...")

    script_content = (
        _SEED_SCRIPT_TEMPLATE
        .replace("__SUPERADMIN_USERNAME__", DEMO_SUPERADMIN_USERNAME)
        .replace("__DEMO_PASSWORD__", DEMO_PASSWORD)
        .replace("__ROSTER__", repr(DEMO_ROSTER))
    )

    fd, script_path = tempfile.mkstemp(suffix=".py", dir=str(BASE_DIR))
    os.close(fd)
    try:
        Path(script_path).write_text(script_content, encoding="utf-8")
        run_with_retry([sys.executable, script_path], env=env, label="seed data demo")
    finally:
        os.remove(script_path)  # dihapus otomatis, tidak ada file sisa di proyek


def verify_anggota_has_view_own_permission(env):
    """
    Memverifikasi bahwa migration Fase 5.1 sudah men-seed
    role_permissions (ANGGOTA -> savings.view_own) secara otomatis.
    TIDAK melakukan INSERT manual — itu sudah resmi dipensiunkan sejak
    migration tersebut ada.
    """
    verify_sql = (
        "SELECT 1 FROM role_permissions rp "
        "JOIN roles r ON r.id = rp.role_id "
        "JOIN permissions p ON p.id = rp.permission_id "
        "WHERE r.code = 'ANGGOTA' AND p.code = 'savings.view_own';"
    )
    result = subprocess.run(
        ["docker", "exec", CONTAINER_NAME, "psql", "-U", DB_USER, "-d", DB_NAME, "-tAc", verify_sql],
        capture_output=True,
        text=True,
    )
    if not result.stdout.strip():
        raise RuntimeError(
            "Verifikasi gagal: role ANGGOTA belum punya permission savings.view_own. "
            "Cek apakah migration seed Fase 5.1 ada dan urutannya benar."
        )
    print("Verifikasi OK: ANGGOTA sudah memiliki savings.view_own (dari migration).")


def cleanup():
    print(f"\nMembersihkan container '{CONTAINER_NAME}'...")
    subprocess.run(["docker", "stop", CONTAINER_NAME], capture_output=True)
    subprocess.run(["docker", "rm", CONTAINER_NAME], capture_output=True)
    print("Container database demo (beserta SEMUA akun di dalamnya) telah dihapus total.")


def main():
    (BASE_DIR / "frontend" / "static").mkdir(parents=True, exist_ok=True)
    # Idempotent: hapus sisa container dari sesi sebelumnya yang mungkin crash/belum ke-cleanup.
    subprocess.run(["docker", "rm", "-f", CONTAINER_NAME], capture_output=True)

    env = os.environ.copy()
    env["DATABASE_URL"] = DATABASE_URL
    env["API_URL"] = API_URL

    try:
        run_cmd([
            "docker", "run", "-d",
            "--name", CONTAINER_NAME,
            "-e", f"POSTGRES_DB={DB_NAME}",
            "-e", f"POSTGRES_USER={DB_USER}",
            "-e", f"POSTGRES_PASSWORD={DB_PASSWORD}",
            "-p", f"{DB_PORT}:5432",
            "postgres:16-alpine",
        ])

        wait_for_postgres_ready()
        run_with_retry(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            env=env,
            label="alembic upgrade head",
        )

        seed_demo_data(env)
        verify_anggota_has_view_own_permission(env)

        print("\n=== Login Cepat ===")
        print(f"SUPERADMIN  : {DEMO_SUPERADMIN_USERNAME} / {DEMO_PASSWORD}")
        print(f"Semua akun kepengurusan & anggota di atas memakai password: {DEMO_PASSWORD}")
        print("Username masing-masing = nomor identitas (lihat tabel di atas, kolom 'Username').")

        print("\n=== Server Demo Berjalan ===")
        print("Tampilan Web  : http://localhost:8000/")
        print("Swagger API   : http://localhost:8000/api/docs")
        print("Tekan Ctrl+C untuk mematikan server dan menghapus SEMUA data demo.\n")

        run_cmd([
            sys.executable, "-m", "uvicorn", "server:app",
            "--port", "8000",
        ], env=env, check=False)

    except KeyboardInterrupt:
        print("\nDihentikan oleh pengguna.")
    finally:
        cleanup()


if __name__ == "__main__":
    main()