# Panduan Automated Testing Fase 2 --- RBAC & Manajemen Keanggotaan

## FastAPI + Pytest + PostgreSQL + Docker Compose

> Dokumen pendamping untuk **Roadmap Koperasi --- Fase 2 (Bagian A): RBAC & Manajemen Keanggotaan**. Fokusnya adalah membuat pengujian otomatis yang dapat dijalankan berulang kali di lingkungan terisolasi, tanpa menyentuh database Supabase atau database development yang berisi data sungguhan.

---

## 1. Tujuan dan cakupan

Panduan ini menyiapkan test suite untuk memeriksa perubahan pada Fase 2 Bagian A:

 1. Skema RBAC: `users`, `roles`, `permissions`, `user_roles`, `role_permissions`.
 2. Login tunggal dan pembuatan token.
 3. Dependency `require_permission(code)` dan penggunaan `HTTPBearer`.
 4. Endpoint pendaftaran anggota, daftar anggota pending, approve, dan reject.
 5. `Member.status` sebagai PostgreSQL ENUM: `PENDING`, `ACTIVE`, `REJECTED`.
 6. `audit_logs` dan sifat atomik perubahan status + pencatatan audit.
 7. Penomoran anggota dengan `SELECT ... FOR UPDATE`.
 8. Soft delete melalui `deleted_at`, termasuk filter pada query baca.
 9. Migration Alembic dan bootstrap SUPERADMIN.
10. Integrasi seluruh komponen melalui API FastAPI.

### 1.1 Jenis test yang digunakan

---

Jenis                   Yang diperiksa          Contoh

---

Unit test               Logika fungsi/service   validasi approve/reject secara terisolasi

Integration test        Interaksi service       audit log, ENUM, FK, row dengan PostgreSQL       lock sungguhan

API test                Request HTTP ke FastAPI register, login, 401, 403, approve

Migration test          Skema dibangun dari     `alembic upgrade head` migration Alembic

Concurrency test        Dua transaksi bekerja   nomor anggota tidak pada waktu berdekatan   kembar

## Bootstrap test          Script pembuatan        role tersedia, username SUPERADMIN              duplikat ditolak

**Catatan:** SQLite bukan pengganti PostgreSQL untuk seluruh pengujian fase ini. SQLite tidak merepresentasikan perilaku PostgreSQL ENUM dan `SELECT ... FOR UPDATE` secara setara. Karena itu, integration test dan concurrency test wajib memakai PostgreSQL.

---

## 2. Prinsip keamanan sebelum mulai

* Jangan pernah arahkan test ke URL Supabase.
* Jangan memakai `.env` development/production sebagai konfigurasi test.
* Gunakan database khusus bernama `koperasi_test` yang berjalan di container.
* Data test harus dibuat oleh fixture/factory, bukan dengan mengandalkan data manual.
* Jangan menjalankan `alembic downgrade` terhadap database utama untuk membersihkan test.
* Setiap test harus dapat dijalankan berulang kali dan tetap menghasilkan hasil yang sama.
* Password, JWT secret, dan kredensial Docker test hanya untuk lingkungan lokal/test.
* Test tidak boleh membuat akun atau anggota dummy ke database non-test.

Sebelum menjalankan perintah apa pun, periksa nilai `DATABASE_URL`. Bila URL mengarah ke Supabase, hentikan proses.

---

## 3. Prasyarat proyek & instalasi dependensi

Struktur proyek FastAPI yang diharapkan pada akhir Fase 2 Bagian A:

``` text
koperasi-full/  (lanjutan dari koperasi-prototype/)
├── scripts/
│   └── seed_superadmin.py       # bootstrap SUPERADMIN pertama (create_admin.py sudah dihapus)
├── app/
│   ├── main.py                  # daftar router aktif (auth, members, savings; admin.py sudah dihapus)
│   ├── core/
│   │   ├── config.py            # konfigurasi BaseSettings (.env / environment variable)
│   │   ├── database.py          # koneksi SQLAlchemy synchronous ke PostgreSQL
│   │   ├── security.py          # hash_password, verify_password, JWT, require_permission(code)
│   │   └── exceptions.py        # exception class + handler terpusat
│   ├── models/
│   │   ├── enums.py             # SavingsType, TransactionType, MemberStatus
│   │   ├── member.py            # user_id FK, status ENUM, deleted_at (tanpa hashed_password)
│   │   ├── savings.py           # SavingsRecord
│   │   ├── user.py              # User
│   │   ├── role.py              # Role, Permission, user_roles, role_permissions
│   │   ├── audit_log.py         # AuditLog
│   │   └── counter.py           # MemberNumberCounter
│   ├── schemas/
│   │   ├── auth.py              # LoginRequest, LoginResponse
│   │   ├── member.py            # MemberCreate, MemberOut
│   │   └── savings.py           # SavingsRequest, BalanceResponse
│   ├── repositories/
│   │   ├── user_repository.py
│   │   ├── audit_log_repository.py
│   │   ├── member_repository.py # semua query baca memfilter deleted_at.is_(None)
│   │   └── savings_repository.py
│   ├── services/
│   │   ├── auth_service.py
│   │   ├── member_service.py    # register, approve/reject + audit log, row locking, soft delete
│   │   └── savings_service.py
│   └── routers/
│       ├── auth.py
│       ├── members.py           # register, pending, approve, reject
│       └── savings.py
├── alembic/
│   ├── env.py
│   └── versions/
├── tests/                       # folder baru yang akan dibuat di panduan ini
├── alembic.ini
├── requirements.txt
├── .env
├── .gitignore
└── README.md
```

Nama modul dan atribut model dalam contoh test mungkin perlu disesuaikan dengan implementasi aktual. Pertahankan kontrak bisnis roadmap: kode permission, status, endpoint, dan perilaku audit tidak boleh diubah hanya agar test menjadi hijau.

### 3.1 Instalasi dependensi test dan update `requirements.txt`

Proyek ini menggunakan **Python 3.11.9** dan **SQLAlchemy synchronous** dengan driver `psycopg2-binary` dan tipe `Session`, konsisten dengan seluruh fase pada roadmap.

**Jangan mengetik manual daftar paket ke `requirements.txt`.** Aktifkan virtual environment (`venv`) proyekmu terlebih dahulu, install paket testing via `pip install`, lalu simpan hasilnya ke `requirements.txt` menggunakan `pip freeze`:

``` bash
# 1. Aktifkan virtual environment di root proyek
source venv/bin/activate        # Windows: venv\Scripts\activate

# 2. Install dependensi testing sesuai versi proyek
pip install pytest==9.2.0 pytest-cov==7.1.0 httpx2==2.16.2 psycopg2-binary==2.9.13

# 3. Simpan seluruh dependensi terbaru ke requirements.txt
pip freeze > requirements.txt
```

> **Catatan:** Di dalam container Docker nanti (`Dockerfile.test`), perintah `pip install -r requirements.txt` akan membaca file hasil `pip freeze` ini. Jadi langkah `pip freeze > requirements.txt` wajib dijalankan sebelum membangun container Docker.

---

## 4. Instalasi dan pengenalan Docker dari nol

Jika kamu belum pernah memakai Docker sebelumnya, baca bagian ini pelan-pelan sebelum membuat file konfigurasi.

### 4.1 Apa itu Docker & Docker Compose (singkat)

* **Docker** menjalankan program di dalam kotak terisolasi bernama **container**. Container punya sistem operasi mini, Python sendiri, dan PostgreSQL sendiri yang terpisah total dari laptopmu dan dari Supabase.
* **Image** adalah cetakan/template untuk membuat container (seperti installer).
* **Docker Compose** adalah alat untuk menjalankan beberapa container sekaligus hanya dengan satu perintah dari satu file konfigurasi (`docker-compose.test.yml`). Dalam proyek ini ada 2 container yang saling terhubung:
  1. `test-db`: database PostgreSQL khusus testing (`koperasi_test`).
  2. `test-runner`: container berisi kode FastAPI + `pytest` milikmu.

### 4.2 Cara install Docker pertama kali

#### Untuk Windows (Windows 10 / 11)

1. Buka terminal PowerShell sebagai Administrator, jalankan:

   ``` powershell
   wsl --install
   ```

   Restart laptop jika diminta (Docker di Windows membutuhkan WSL 2).
2. Unduh **Docker Desktop for Windows** dari situs resmi `https://www.docker.com/products/docker-desktop/`.
3. Jalankan installer dan pastikan opsi **"Use WSL 2 instead of Hyper-V"** tercentang.
4. Setelah selesai, buka aplikasi **Docker Desktop** dari Start Menu dan tunggu hingga ikon paus di pojok kanan bawah taskbar berhenti bergerak (status tertulis **Engine running**).

#### Untuk macOS

1. Unduh **Docker Desktop for Mac** dari `https://www.docker.com/products/docker-desktop/` (pilih **Apple Silicon** untuk chip M1/M2/M3/M4, atau **Intel Chip** untuk Mac Intel).
2. Buka file `.dmg`, seret ikon Docker ke folder **Applications**.
3. Buka aplikasi **Docker** dari Applications dan tunggu sampai ikon paus di menu bar atas berstatus **Docker Desktop is running**.

#### Untuk Linux (Ubuntu/Debian)

1. Jalankan perintah berikut di terminal:

   ``` bash
   sudo apt-get update
   sudo apt-get install -y docker.io docker-compose-v2
   sudo systemctl enable --now docker
   sudo usermod -aG docker $USER
   ```
2. Logout lalu login kembali ke Linux agar perintah `docker` bisa dijalankan tanpa `sudo`.

### 4.3 Verifikasi Docker siap dipakai

Buka terminal baru (di VS Code atau terminal sistem), lalu jalankan dua perintah ini:

``` bash
docker --version
docker compose version
```

Pastikan keduanya menampilkan nomor versi tanpa error (contoh: `Docker version 27.x.x` dan `Docker Compose version v2.x.x`).

> **Penting:** Di Windows dan macOS, aplikasi **Docker Desktop harus selalu dalam keadaan terbuka/menyala** setiap kali kamu menjalankan perintah `docker compose`. Jika Docker Desktop tertutup, terminal akan menampilkan error `Cannot connect to the Docker daemon`.

### 4.4 Buat file `Dockerfile.test`

Buat file baru bernama `Dockerfile.test` (tanpa ekstensi `.txt`/`.py`) di root folder proyek (`koperasi-full/Dockerfile.test`):

``` dockerfile
FROM python:3.11.9-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["pytest", "-q"]
```

**Penjelasan tiap baris untuk pemula:**

* `FROM python:3.11.9-slim`: mengunduh lingkungan Linux ringan yang sudah terpasang **Python 3.11.9**.
* `WORKDIR /app`: membuat folder `/app` di dalam container sebagai folder kerja utama.
* `RUN apt-get install ... libpq-dev`: memasang library sistem Linux yang dibutuhkan `psycopg2-binary` agar bisa terhubung ke PostgreSQL.
* `COPY requirements.txt .` & `RUN pip install ...`: menyalin `requirements.txt` ke container lalu meng-install seluruh paket Python di dalamnya.
* `COPY . .`: menyalin seluruh kode proyek (`app/`, `alembic/`, `tests/`, `scripts/`, `alembic.ini`) ke dalam container.
* `CMD ["pytest", "-q"]`: perintah bawaan saat container dijalankan.

### 4.5 Buat file `docker-compose.test.yml`

Buat file baru bernama `docker-compose.test.yml` di root folder proyek (`koperasi-full/docker-compose.test.yml`):

``` yaml
services:
  test-db:
    image: postgres:16-alpine
    container_name: koperasi-test-db
    environment:
      POSTGRES_DB: koperasi_test
      POSTGRES_USER: koperasi_test
      POSTGRES_PASSWORD: test_only_password
    ports:
      - "55432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U koperasi_test -d koperasi_test"]
      interval: 3s
      timeout: 3s
      retries: 20
    volumes:
      - koperasi_test_data:/var/lib/postgresql/data
    networks:
      - koperasi-test-network

  test-runner:
    build:
      context: .
      dockerfile: Dockerfile.test
    container_name: koperasi-test-runner
    environment:
      APP_ENV: test
      DATABASE_URL: postgresql+psycopg2://koperasi_test:test_only_password@test-db:5432/koperasi_test
      SECRET_KEY: test-secret-key-change-for-local-test-only
      ACCESS_TOKEN_EXPIRE_MINUTES: 30
    depends_on:
      test-db:
        condition: service_healthy
    networks:
      - koperasi-test-network
    command: >
      sh -c "python -c 'import os; url = os.environ[\"DATABASE_URL\"]; assert \"koperasi_test\" in url and \"test-db\" in url and \"supabase\" not in url, f\"Unsafe DATABASE_URL: {url}\"' &&
             alembic upgrade head &&
             pytest -q"

volumes:
  koperasi_test_data:

networks:
  koperasi-test-network:
    driver: bridge
```

**Hal penting yang perlu dipahami dari file di atas:**

1. **Bagaimana `DATABASE_URL` menimpa `.env` Supabase?** Pydantic `BaseSettings` (`app/core/config.py`) memiliki aturan prioritas bawaan: **environment variable dari sistem/container selalu menang atas isi file `.env`**. Jadi meskipun file `.env` milikmu ikut tersalin ke dalam container dan masih berisi URL Supabase, `settings.database_url` di dalam container otomatis membaca `postgresql+psycopg2://koperasi_test:...@test-db:5432/koperasi_test` dari bagian `environment:` di atas.
2. **Hostname `test-db`**: di dalam jaringan internal Docker Compose, container `test-runner` memanggil database dengan nama servicenya (`test-db`), bukan `localhost`.
3. **Port `55432:5432`**: jika kamu ingin mengintip database test dari laptopmu menggunakan DBeaver/pgAdmin/TablePlus, hubungkan ke `localhost` port `55432`.

### 4.6 Abaikan file dan artefak test di Git

Tambahkan baris berikut ke `.gitignore` bila belum ada:

``` gitignore
.pytest_cache/
.coverage
htmlcov/
__pycache__/
*.py[cod]
.env.test
```

Jangan masukkan password nyata atau secret production ke repository.

---

## 5. Verifikasi konfigurasi aplikasi & Alembic (`config.py`, `database.py`, `env.py`)

**Kamu tidak perlu menulis ulang `app/core/config.py`, `app/core/database.py`, atau `alembic/env.py` menjadi `os.getenv(...)` jika sudah mengikuti pola `BaseSettings` dari Fase 1.**

Pola `settings` dari Fase 1 (`app/core/config.py`) **sudah cukup dan sepenuhnya kompatibel dengan Docker**, karena `pydantic-settings` otomatis membaca environment variable dari Docker Compose (`DATABASE_URL`, `SECRET_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES`) sebelum membaca `.env`.

Cukup **periksa** (bukan ganti total) tiga file berikut agar sesuai dengan proyekmu:

1. **`app/core/config.py`** --- pastikan sudah memakai `BaseSettings` dari Fase 1:

   ``` python
   # File: app/core/config.py (sudah ada dari Fase 1, cukup pastikan sesuai)
   from pydantic_settings import BaseSettings
   
   class Settings(BaseSettings):
       database_url: str
       secret_key: str
       access_token_expire_minutes: int = 30
   
       class Config:
           env_file = ".env"
   
   settings = Settings()
   ```
2. **`app/core/database.py`** --- biarkan tetap memakai `settings.database_url` dari Fase 1:

   ``` python
   # File: app/core/database.py (sudah ada dari Fase 1, cukup pastikan sesuai)
   from sqlalchemy import create_engine
   from sqlalchemy.orm import declarative_base, sessionmaker
   from app.core.config import settings
   
   engine = create_engine(settings.database_url, pool_pre_ping=True)
   SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
   Base = declarative_base()
   
   def get_db():
       db = SessionLocal()
       try:
           yield db
       finally:
           db.close()
   ```

   *Yang perlu dipastikan:* tidak ada file lain di proyek yang membuat `create_engine(...)` kedua dengan URL Supabase yang ditulis langsung (hardcoded).
3. **`alembic/env.py`** --- pastikan baris URL tetap memakai `settings.database_url` dari Fase 1, dan **tambahkan import seluruh model baru Fase 2** agar `target_metadata = Base.metadata` mengenali semua tabel:

   ``` python
   # File: alembic/env.py (edit bagian import model pada file yang sudah ada)
   from app.core.config import settings
   from app.core.database import Base
   from app.models.member import Member
   from app.models.savings import SavingsRecord
   # Pastikan model baru Fase 2 ikut di-import di sini:
   from app.models.user import User
   from app.models.role import Role, Permission
   from app.models.audit_log import AuditLog
   from app.models.counter import MemberNumberCounter
   
   config = context.config
   config.set_main_option("sqlalchemy.url", settings.database_url)
   target_metadata = Base.metadata
   ```

   *(Hapus import `from app.models.admin import Admin` jika file `admin.py` sudah dipensiunkan pada Fase 2 Langkah 3).*

---

## 6. Konfigurasi pytest

### 6.1 Buat `pytest.ini`

Buat file `pytest.ini` di root proyek (`koperasi-full/pytest.ini`):

``` ini
[pytest]
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
addopts = -ra --strict-markers
markers =
    unit: unit test tanpa database
    integration: test dengan PostgreSQL
    api: test endpoint FastAPI
    migration: test migration Alembic
    concurrency: test konkurensi database
    bootstrap: test pembuatan SUPERADMIN awal
```

### 6.2 Struktur folder test

Buat struktur folder `tests/` di root proyek (`koperasi-full/tests/`):

``` text
tests/
├── conftest.py
├── factories/
│   ├── __init__.py
│   ├── user_factory.py
│   └── member_factory.py
├── unit/
│   ├── test_auth_service.py
│   ├── test_member_service.py
│   └── test_member_number.py
├── integration/
│   ├── test_rbac_permissions.py
│   ├── test_member_registration.py
│   ├── test_member_approval.py
│   ├── test_audit_logs.py
│   ├── test_soft_delete.py
│   ├── test_member_enum.py
│   ├── test_member_number_concurrency.py
│   └── test_seed_superadmin.py
├── api/
│   ├── test_auth_api.py
│   └── test_member_api.py
└── migration/
    └── test_migrations.py
```

---

## 7. Fixture database dan FastAPI

### 7.1 Buat `tests/conftest.py`

Buat file baru **`tests/conftest.py`**. Fixture berikut menggunakan database yang sudah dimigrasikan oleh perintah `alembic upgrade head` di container. Test berjalan dalam transaksi dan di-rollback setelah selesai. Di sini pengecekan `os.getenv` digunakan khusus sebagai pengaman ganda (guardrail) di layer test agar test langsung berhenti jika dijalankan di luar Docker test.

``` python
# File: tests/conftest.py (file baru)
import os
import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# Pengaman wajib: pastikan test hanya jalan di container Docker test.
if os.getenv("APP_ENV") != "test":
    raise RuntimeError("Test hanya boleh dijalankan dengan APP_ENV=test")

from app.core.config import settings
from app.core.database import get_db
from app.main import app
from fastapi.testclient import TestClient

if "koperasi_test" not in settings.database_url or "test-db" not in settings.database_url:
    raise RuntimeError(
        "DATABASE_URL bukan database Docker test yang diharapkan. "
        "Test dibatalkan untuk mencegah akses ke database lain."
    )

test_engine = create_engine(settings.database_url, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)

@pytest.fixture()
def db_session():
    connection = test_engine.connect()
    transaction = connection.begin()

    session = TestingSessionLocal(bind=connection)
    nested = connection.begin_nested()

    @event.listens_for(session, "after_transaction_end")
    def restart_savepoint(sess, trans):
        nonlocal nested
        if trans.nested and not trans._parent.nested:
            nested = connection.begin_nested()

    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()

@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()
```

**Catatan transaksi:** penggunaan `SAVEPOINT` (`begin_nested`) di atas memastikan bahwa meskipun service memanggil `db.commit()`, seluruh perubahan selama satu fungsi test tetap berada di dalam transaksi luar dan akan di-rollback otomatis saat test selesai. Namun, jika service membuat koneksi baru langsung melalui `SessionLocal()` (bukan `get_db`), isolasi ini tidak berlaku. Refactor agar session selalu diinjeksi.

Jangan menjalankan test paralel (`pytest-xdist`) dengan satu database dan strategi transaksi bersama ini sebelum isolasi per worker disiapkan.

### 7.2 Fixture autentikasi dan data

Buat file kosong `tests/factories/__init__.py`, lalu buat dua file factory berikut sesuai atribut wajib model aktual:

1. **`tests/factories/user_factory.py`** (file baru):

``` python
# File: tests/factories/user_factory.py (file baru)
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
```

2. **`tests/factories/member_factory.py`** (file baru — sesuaikan field wajib pada `Member` di proyek):

``` python
# File: tests/factories/member_factory.py (file baru)
from uuid import uuid4
from app.models.enums import MemberStatus
from app.models.member import Member

# Mengambil 16 digit unik dari UUID4 agar tidak bentrok dengan unique constraint
def _unique_identity_number() -> str:
    return f"{uuid4().int % (10**16):016d}"

def create_pending_member(db, user, **overrides):
    data = {
        "user_id": user.id,
        "status": MemberStatus.PENDING,
        "full_name": "Test Member",
        "identity_number": _unique_identity_number(),
    }
    data.update(overrides)

    member = Member(**data)
    db.add(member)
    db.flush()
    return member
```

Jangan menyalin field contoh yang dikomentari jika nama/kolom tersebut tidak ada pada model aktual.

---

## 8. Test login dan autentikasi

Seluruh kode pada bagian 8.1 dan 8.2 diletakkan di dalam **satu file yang sama**, yaitu **`tests/api/test_auth_api.py`**.

### 8.1 Login berhasil

Buat file **`tests/api/test_auth_api.py`**:

``` python
# File: tests/api/test_auth_api.py (file baru)
import pytest
from tests.factories.user_factory import create_user

@pytest.mark.api
def test_login_success(client, db_session):
    create_user(
        db_session,
        username="login-test",
        password="StrongTestPassword123!",
    )
    db_session.flush()

    response = client.post(
        "/auth/login",
        json={
            "username": "login-test",
            "password": "StrongTestPassword123!",
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["token_type"].lower() == "bearer"
```

### 8.2 Username tidak ada dan password salah

Kedua kondisi harus memberikan pesan generik yang sama agar tidak membocorkan username valid. **Tambahkan fungsi berikut di bagian bawah file yang sama (`tests/api/test_auth_api.py`)** tanpa mengulang `import`:

``` python
# Lanjutan file: tests/api/test_auth_api.py (tidak perlu buat file baru atau ulang import)
@pytest.mark.api
def test_login_wrong_password_returns_generic_error(client, db_session):
    create_user(
        db_session,
        username="known-user",
        password="CorrectPassword123!",
    )
    db_session.flush()

    response = client.post(
        "/auth/login",
        json={
            "username": "known-user",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Username atau password salah"

@pytest.mark.api
def test_login_unknown_username_returns_same_generic_error(client):
    response = client.post(
        "/auth/login",
        json={
            "username": "unknown-user",
            "password": "AnyPassword123!",
        },
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Username atau password salah"
```

---

## 9. Test RBAC dan `require_permission`

Ini termasuk pengujian prioritas tertinggi pada Fase 2. Pastikan tiga kondisi diuji: punya permission, tidak punya permission, dan token tidak valid.

Seluruh fungsi test pada bagian **9.2 sampai 9.6** diletakkan berurutan di dalam **satu file yang sama**, yaitu **`tests/integration/test_rbac_permissions.py`**.

### 9.1 Helper membuat token test

Helper `make_auth_headers` **tidak perlu dibuatkan file baru** karena sudah kamu tulis di **`tests/factories/user_factory.py`** (Bagian 7.2). Cukup import `make_auth_headers` dari `tests.factories.user_factory` di file test.

### 9.2 User dengan permission berhasil

Buat file baru **`tests/integration/test_rbac_permissions.py`**:

``` python
# File: tests/integration/test_rbac_permissions.py (file baru)
import pytest
from tests.factories.user_factory import (
    create_user,
    get_or_create_role,
    get_or_create_permission,
    assign_role,
    grant_permission,
    make_auth_headers,
)
from tests.factories.member_factory import create_pending_member

@pytest.mark.integration
@pytest.mark.api
def test_user_with_permission_can_view_pending(client, db_session):
    user = create_user(db_session, username="reviewer")
    role = get_or_create_role(db_session, "REVIEWER")
    permission = get_or_create_permission(db_session, "members.view_pending")

    assign_role(db_session, user, role)
    grant_permission(db_session, role, permission)
    db_session.flush()

    response = client.get(
        "/members/pending",
        headers=make_auth_headers(user),
    )

    assert response.status_code == 200
```

Hasil `200` mengasumsikan endpoint dapat mengembalikan daftar kosong.

### 9.3 User tanpa permission ditolak

**Tambahkan ke bagian bawah file yang sama (`tests/integration/test_rbac_permissions.py`)** tanpa mengulang `import`:

``` python
# Lanjutan file: tests/integration/test_rbac_permissions.py
@pytest.mark.integration
@pytest.mark.api
def test_user_without_permission_gets_403(client, db_session):
    user = create_user(db_session, username="ordinary-user")
    role = get_or_create_role(db_session, "NO_PENDING_ACCESS")
    assign_role(db_session, user, role)
    db_session.flush()

    response = client.get(
        "/members/pending",
        headers=make_auth_headers(user),
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Tidak punya izin untuk aksi ini"
```

### 9.4 Token tidak valid ditolak

**Tambahkan ke bagian bawah file yang sama (`tests/integration/test_rbac_permissions.py`)**:

``` python
# Lanjutan file: tests/integration/test_rbac_permissions.py
@pytest.mark.api
def test_invalid_token_gets_401(client):
    response = client.get(
        "/members/pending",
        headers={"Authorization": "Bearer invalid-token"},
    )

    assert response.status_code == 401
```

### 9.5 Tidak ada token ditolak

**Tambahkan ke bagian bawah file yang sama (`tests/integration/test_rbac_permissions.py`)**:

``` python
# Lanjutan file: tests/integration/test_rbac_permissions.py
@pytest.mark.api
def test_missing_token_is_rejected(client):
    response = client.get("/members/pending")
    assert response.status_code in (401, 403)
```

Kode status untuk token yang tidak ada dapat bergantung pada versi/configuration `HTTPBearer`. Tetapkan satu perilaku konsisten di aplikasi dan sesuaikan assertion dengan kontrak API yang dipilih.

### 9.6 Permission granular tidak boleh tertukar

Uji bahwa permission `members.approve` tidak otomatis memberi akses `members.reject`, dan sebaliknya.

**Kenapa harus memakai `member.id` valid dari factory, bukan angka `1`?** Di FastAPI, dependency `require_permission("members.reject")` dievaluasi sebelum isi fungsi endpoint dijalankan, sehingga request tanpa izin langsung ditolak dengan `403`. Namun, jika suatu saat urutan pengecekan diubah (misalnya service mencari data member dulu sebelum mengecek izin), ID `1` yang di-*hardcode* bisa menghasilkan error `400/404` ("Anggota tidak ditemukan") alih-alih `403`. Dengan membuat data anggota sungguhan via `create_pending_member` dan memanggil `/members/{member.id}/reject`, test ini dipastikan benar-benar menguji penolakan RBAC.

**Tambahkan ke bagian bawah file yang sama (`tests/integration/test_rbac_permissions.py`)**:

``` python
# Lanjutan file: tests/integration/test_rbac_permissions.py
@pytest.mark.integration
def test_approve_permission_does_not_grant_reject_permission(
    client, db_session
):
    user = create_user(db_session, username="approver-only")
    member_user = create_user(db_session, username="target-member-reject")
    member = create_pending_member(db_session, member_user)

    role = get_or_create_role(db_session, "APPROVER_ONLY")
    approve_permission = get_or_create_permission(db_session, "members.approve")

    assign_role(db_session, user, role)
    grant_permission(db_session, role, approve_permission)
    db_session.flush()

    headers = make_auth_headers(user)
    response = client.post(f"/members/{member.id}/reject", headers=headers)

    assert response.status_code == 403
```

---

## 10. Test pendaftaran, approval anggota, dan audit log

Bagian ini dibagi ke dalam **3 file** sesuai tanggung jawabnya:

* **10.1**: `tests/integration/test_member_registration.py`
* **10.2 – 10.5**: `tests/integration/test_member_approval.py`
* **10.6**: `tests/integration/test_audit_logs.py`

### 10.1 Pendaftaran anggota membuat `User`, `Member`, dan role `ANGGOTA` secara atomik

Buat file baru **`tests/integration/test_member_registration.py`**:

``` python
# File: tests/integration/test_member_registration.py (file baru)
import pytest
from app.models.user import User
from app.models.enums import MemberStatus
from app.schemas.member import MemberCreate
from app.services.member_service import register_member

@pytest.mark.integration
def test_register_member_creates_user_member_and_anggota_role(db_session):
    payload = MemberCreate(
        full_name="Budi Santoso",
        identity_number="3201010101900001",
        password="StrongMemberPassword123!",
    )

    member = register_member(db_session, payload)
    db_session.refresh(member)

    assert member.status == MemberStatus.PENDING
    assert member.member_number is None
    assert member.user_id is not None

    user = db_session.query(User).filter(User.id == member.user_id).one()
    assert user.hashed_password != "StrongMemberPassword123!"
```

Sesuaikan field pada `MemberCreate` apabila pada Fase 2 ditambahkan kolom `username` terpisah dari `identity_number`.

### 10.2 Approve mengubah status dan membuat nomor anggota

Buat file baru **`tests/integration/test_member_approval.py`**:

``` python
# File: tests/integration/test_member_approval.py (file baru)
import pytest
from app.models.enums import MemberStatus
from app.models.audit_log import AuditLog
from app.services.member_service import approve_member, reject_member
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_pending_member

@pytest.mark.integration
def test_approve_member_changes_status_and_creates_audit_log(db_session):
    actor = create_user(db_session, username="approver")
    member_user = create_user(db_session, username="member-to-approve")
    member = create_pending_member(db_session, member_user)
    db_session.flush()

    approved = approve_member(
        db_session,
        member.id,
        actor_user_id=actor.id,
    )

    db_session.refresh(approved)

    assert approved.status == MemberStatus.ACTIVE
    assert approved.member_number is not None

    log = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.user_id == actor.id,
            AuditLog.action == "APPROVE",
            AuditLog.entity == "member",
            AuditLog.entity_id == member.id,
        )
        .one()
    )

    assert log.old_value["status"] == "PENDING"
    assert log.new_value["status"] == "ACTIVE"
    assert log.new_value["member_number"] == approved.member_number
```

### 10.3 Reject mengubah status dan membuat audit log

**Tambahkan ke bagian bawah file yang sama (`tests/integration/test_member_approval.py`)** tanpa mengulang `import`:

``` python
# Lanjutan file: tests/integration/test_member_approval.py
@pytest.mark.integration
def test_reject_member_changes_status_and_creates_audit_log(db_session):
    actor = create_user(db_session, username="rejector")
    member_user = create_user(db_session, username="member-to-reject")
    member = create_pending_member(db_session, member_user)
    db_session.flush()

    rejected = reject_member(
        db_session,
        member.id,
        actor_user_id=actor.id,
    )

    db_session.refresh(rejected)

    assert rejected.status == MemberStatus.REJECTED

    log = (
        db_session.query(AuditLog)
        .filter(
            AuditLog.user_id == actor.id,
            AuditLog.action == "REJECT",
            AuditLog.entity == "member",
            AuditLog.entity_id == member.id,
        )
        .one()
    )

    assert log.old_value["status"] == "PENDING"
    assert log.new_value["status"] == "REJECTED"
```

### 10.4 Anggota yang sudah diproses tidak boleh diproses ulang

**Tambahkan ke bagian bawah file yang sama (`tests/integration/test_member_approval.py`)**:

``` python
# Lanjutan file: tests/integration/test_member_approval.py
@pytest.mark.integration
def test_approve_already_processed_member_is_rejected(db_session):
    actor = create_user(db_session, username="approver-again")
    member_user = create_user(db_session, username="already-active-user")
    member = create_pending_member(
        db_session,
        member_user,
        status=MemberStatus.ACTIVE,
    )
    db_session.flush()

    with pytest.raises(ValueError, match="sudah diproses"):
        approve_member(db_session, member.id, actor_user_id=actor.id)
```

Buat test serupa untuk `reject_member` ketika status bukan `PENDING`.

### 10.5 Anggota tidak ditemukan

**Tambahkan ke bagian bawah file yang sama (`tests/integration/test_member_approval.py`)**:

``` python
# Lanjutan file: tests/integration/test_member_approval.py
@pytest.mark.integration
def test_approve_unknown_member_raises_error(db_session):
    actor = create_user(db_session, username="actor-missing-member")

    with pytest.raises(ValueError, match="tidak ditemukan"):
        approve_member(db_session, 99999999, actor_user_id=actor.id)
```

### 10.6 Audit dan perubahan status harus atomik

Tujuan test: jangan sampai status berubah tetapi audit log gagal tersimpan, atau audit log tersimpan sementara perubahan status dibatalkan.

Buat file baru **`tests/integration/test_audit_logs.py`**:

``` python
# File: tests/integration/test_audit_logs.py (file baru)
import pytest
import app.services.member_service as service
from app.models.member import Member
from app.models.enums import MemberStatus
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_pending_member

@pytest.mark.integration
def test_approval_rolls_back_if_audit_creation_fails(
    db_session, monkeypatch
):
    actor = create_user(db_session, username="actor-audit-failure")
    member_user = create_user(db_session, username="member-audit-failure")
    member = create_pending_member(db_session, member_user)
    db_session.commit()

    def fail_audit(*args, **kwargs):
        raise RuntimeError("simulated audit failure")

    monkeypatch.setattr(
        service.audit_log_repository,
        "create",
        fail_audit,
    )

    with pytest.raises(RuntimeError):
        service.approve_member(
            db_session,
            member.id,
            actor_user_id=actor.id,
        )

    db_session.rollback()
    db_session.expire_all()

    persisted = db_session.query(Member).filter(Member.id == member.id).one()
    assert persisted.status == MemberStatus.PENDING
```

**Penting:** service pada roadmap melakukan `db.commit()` setelah perubahan dan audit dibuat. Agar atomicity terjamin saat exception sebelum commit, service harus melakukan rollback pada exception atau membiarkan pemanggil mengelola transaksi dengan jelas. Pola transaksi harus konsisten; jangan menambahkan commit di repository audit.

---

## 11. Test PostgreSQL ENUM `Member.status`

Pastikan database benar-benar menolak status di luar nilai ENUM. Test ini harus berjalan di PostgreSQL, bukan SQLite.

Buat file baru **`tests/integration/test_member_enum.py`** (kedua fungsi test berada dalam file yang sama):

``` python
# File: tests/integration/test_member_enum.py (file baru)
import pytest
from sqlalchemy.exc import DBAPIError
from app.models.member import Member
from app.models.enums import MemberStatus
from tests.factories.user_factory import create_user

@pytest.mark.integration
def test_database_rejects_invalid_member_status(db_session):
    # Buat user terlebih dahulu dan isi field wajib Member sesuai model.
    user = create_user(db_session, username="enum-invalid-user")

    member = Member(
        user_id=user.id,
        status="NOT_A_REAL_STATUS",
        # Isi field wajib lain sesuai model aktual.
    )
    db_session.add(member)

    with pytest.raises(DBAPIError):
        db_session.flush()

    db_session.rollback()

@pytest.mark.integration
def test_member_status_enum_accepts_defined_values(db_session):
    assert {item.value for item in MemberStatus} == {
        "PENDING",
        "ACTIVE",
        "REJECTED",
    }
```

Jika SQLAlchemy menolak nilai sebelum query dikirim, jenis exception dapat berupa `StatementError`. Pilih assertion yang sesuai dengan perilaku versi SQLAlchemy dan pastikan database juga memiliki ENUM yang benar.

---

## 12. Test soft delete

Seluruh fungsi pada bagian 12.1 dan 12.2 diletakkan di dalam **satu file yang sama**, yaitu **`tests/integration/test_soft_delete.py`**.

### 12.1 Soft delete mengisi `deleted_at`, bukan menghapus row

Buat file baru **`tests/integration/test_soft_delete.py`**:

``` python
# File: tests/integration/test_soft_delete.py (file baru)
import pytest
from app.models.member import Member
from app.services.member_service import soft_delete_member, list_members
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_pending_member

@pytest.mark.integration
def test_soft_delete_keeps_member_row(db_session):
    user = create_user(db_session, username="soft-delete-user")
    member = create_pending_member(db_session, user)
    db_session.flush()

    soft_delete_member(db_session, member.id)
    db_session.flush()

    stored = db_session.query(Member).filter(Member.id == member.id).one()

    assert stored.deleted_at is not None
```

Sesuaikan nama dan signature fungsi soft delete dengan implementasi aktual. Roadmap menunjukkan pola `member.deleted_at = func.now()`; nama service belum ditentukan secara eksplisit.

### 12.2 Anggota terhapus tidak muncul di listing

**Tambahkan ke bagian bawah file yang sama (`tests/integration/test_soft_delete.py`)** tanpa mengulang `import`:

``` python
# Lanjutan file: tests/integration/test_soft_delete.py
@pytest.mark.integration
def test_deleted_member_is_excluded_from_list(db_session):
    active_user = create_user(db_session, username="visible-member-user")
    deleted_user = create_user(db_session, username="deleted-member-user")

    visible = create_pending_member(db_session, active_user)
    hidden = create_pending_member(db_session, deleted_user)
    db_session.flush()

    soft_delete_member(db_session, hidden.id)

    results = list_members(db_session)
    result_ids = {item.id for item in results}

    assert visible.id in result_ids
    assert hidden.id not in result_ids
```

### 12.3 Audit seluruh jalur baca

Tambahkan juga test ke **`tests/integration/test_soft_delete.py`** untuk setiap repository method yang mengambil anggota: - `list_all` - `get_by_id` - pencarian berdasarkan nomor anggota - pencarian identitas anggota - daftar pending - detail anggota - jalur login/validasi status anggota, sesuai kebijakan aplikasi

Untuk setiap fungsi, pastikan row dengan `deleted_at IS NOT NULL` tidak dikembalikan. Jangan hanya menguji `list_all`.

---

## 13. Test penomoran anggota dan concurrency

Seluruh fungsi pada bagian 13.1 dan 13.2 diletakkan di dalam **satu file yang sama**, yaitu **`tests/integration/test_member_number_concurrency.py`**.

### 13.1 Nomor anggota bertambah

Buat file baru **`tests/integration/test_member_number_concurrency.py`**:

``` python
# File: tests/integration/test_member_number_concurrency.py (file baru)
import threading
from concurrent.futures import ThreadPoolExecutor
import pytest
from app.core.database import SessionLocal
from app.services.member_service import generate_member_number

@pytest.mark.integration
def test_member_number_counter_increments(db_session):
    first = generate_member_number(db_session)
    second = generate_member_number(db_session)

    assert first != second
```

Jika format nomor mengikuti `UB{tahun}-{nomor:03d}`, tambahkan assertion format berdasarkan tahun test yang dikontrol. Hindari mengunci test ke tahun kalender tertentu.

### 13.2 Dua transaksi tidak menghasilkan nomor kembar

Test concurrency perlu dua koneksi/session database yang berbeda. Jangan menggunakan fixture `db_session` yang sama untuk dua thread.

**Tambahkan ke bagian bawah file yang sama (`tests/integration/test_member_number_concurrency.py`)** tanpa mengulang `import`:

``` python
# Lanjutan file: tests/integration/test_member_number_concurrency.py
@pytest.mark.integration
@pytest.mark.concurrency
def test_concurrent_number_generation_is_unique():
    barrier = threading.Barrier(2)

    def generate():
        db = SessionLocal()
        try:
            barrier.wait(timeout=10)
            number = generate_member_number(db)
            db.commit()
            return number
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(generate) for _ in range(2)]
        numbers = [future.result(timeout=30) for future in futures]

    assert len(numbers) == 2
    assert len(set(numbers)) == 2
```

**Batasan penting:** test ini menguji `generate_member_number` secara bersamaan, tetapi bukan seluruh alur `approve_member`. Untuk menguji alur approval sesungguhnya, buat dua anggota pending dan jalankan dua approval pada dua session terpisah, lalu pastikan: - keduanya berstatus `ACTIVE`; - `member_number` keduanya berbeda; - masing-masing memiliki audit log `APPROVE`; - tidak ada counter yang mundur atau nomor duplikat.

### 13.3 Potensi race saat counter tahun pertama belum ada

Implementasi contoh roadmap melakukan `SELECT ... FOR UPDATE`, lalu `INSERT` jika row counter belum ada. Ketika dua transaksi pertama berjalan bersamaan pada tahun yang sama, keduanya bisa sama-sama tidak menemukan row dan mencoba membuat row tahun tersebut.

Karena itu, test concurrency harus dijalankan pada kondisi counter tahun berjalan belum ada. Implementasi perlu menangani konflik insert, misalnya dengan insert atomik PostgreSQL (`INSERT ... ON CONFLICT ...`) atau strategi lock lain yang benar. Jangan menganggap `SELECT ... FOR UPDATE` mengunci row yang belum ada.

Tambahkan unique constraint/primary key pada `year` dan pastikan mekanisme retry/atomic increment telah diuji. Test harus gagal bila terjadi `IntegrityError` yang tidak ditangani atau nomor ganda.

---

## 14. Test endpoint anggota

Buat file baru **`tests/api/test_member_api.py`** untuk menguji seluruh endpoint anggota (`GET /members/pending`, `POST /members/{id}/approve`, dan `POST /members/{id}/reject`) secara lengkap end-to-end melalui HTTP client.

---

Endpoint                       Permission wajib         Hasil saat diizinkan

---

`GET /members/pending`         `members.view_pending`   `200`

`POST /members/{id}/approve`   `members.approve`        `200`

## `POST /members/{id}/reject`    `members.reject`         `200`

Untuk setiap endpoint, minimal uji: - tanpa token → ditolak; - token tidak valid → `401`; - user valid tanpa permission → `403`; - user dengan permission tepat → berhasil (`200`); - ID anggota tidak ada → `400` (sesuai `HTTPException(status_code=400)` pada router roadmap); - anggota bukan `PENDING` → `400` (tidak dapat diproses ulang); - response body berisi status yang benar.

Isi lengkap **`tests/api/test_member_api.py`**:

``` python
# File: tests/api/test_member_api.py (file baru)
import pytest
from app.models.enums import MemberStatus
from tests.factories.user_factory import (
    create_user,
    get_or_create_role,
    get_or_create_permission,
    assign_role,
    grant_permission,
    make_auth_headers,
)
from tests.factories.member_factory import create_pending_member

def _user_with_permission(db_session, username: str, perm_code: str):
    user = create_user(db_session, username=username)
    role = get_or_create_role(db_session, f"ROLE_{perm_code.upper()}")
    permission = get_or_create_permission(db_session, perm_code)
    assign_role(db_session, user, role)
    grant_permission(db_session, role, permission)
    db_session.flush()
    return user

@pytest.mark.api
def test_list_pending_endpoint_returns_pending_members(client, db_session):
    actor = _user_with_permission(db_session, "api-viewer", "members.view_pending")
    member_user = create_user(db_session, username="pending-member-api")
    pending = create_pending_member(db_session, member_user)
    db_session.flush()

    response = client.get("/members/pending", headers=make_auth_headers(actor))
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert pending.id in ids

@pytest.mark.api
def test_approve_endpoint_requires_approve_permission_and_succeeds(
    client, db_session
):
    actor = _user_with_permission(db_session, "api-approver", "members.approve")
    member_user = create_user(db_session, username="api-member-approve")
    member = create_pending_member(db_session, member_user)
    db_session.flush()

    response = client.post(
        f"/members/{member.id}/approve",
        headers=make_auth_headers(actor),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ACTIVE"
    assert body["member_number"] is not None

@pytest.mark.api
def test_approve_endpoint_rejects_already_processed_or_missing_member(
    client, db_session
):
    actor = _user_with_permission(db_session, "api-approver-err", "members.approve")
    member_user = create_user(db_session, username="api-member-active")
    member = create_pending_member(
        db_session, member_user, status=MemberStatus.ACTIVE
    )
    db_session.flush()
    headers = make_auth_headers(actor)

    # 1. Sudah ACTIVE tidak boleh diproses ulang -> 400
    res_duplicate = client.post(f"/members/{member.id}/approve", headers=headers)
    assert res_duplicate.status_code == 400

    # 2. ID tidak ditemukan -> 400
    res_missing = client.post("/members/99999999/approve", headers=headers)
    assert res_missing.status_code == 400

@pytest.mark.api
def test_reject_endpoint_succeeds_with_reject_permission(client, db_session):
    actor = _user_with_permission(db_session, "api-rejector", "members.reject")
    member_user = create_user(db_session, username="api-member-reject")
    member = create_pending_member(db_session, member_user)
    db_session.flush()

    response = client.post(
        f"/members/{member.id}/reject",
        headers=make_auth_headers(actor),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "REJECTED"
```

---

## 15. Test migration Alembic

Bagian ini terdiri dari **dua hal**: (A) perintah terminal manual untuk memverifikasi struktur migration di dalam container Docker, dan (B) file test otomatis **`tests/migration/test_migrations.py`** agar verifikasi data referensi RBAC dan tabel ikut berjalan otomatis saat `pytest` dieksekusi.

### 15.1 Pemeriksaan manual lewat terminal Docker

Saat kamu menjalankan Perintah Utama Docker (Bagian 17.1), `alembic upgrade head` sudah otomatis dijalankan sebelum `pytest`. Jika kamu ingin mengecek status revisi Alembic secara manual di dalam container, jalankan perintah ini di terminal folder root proyek:

``` bash
docker compose -f docker-compose.test.yml up -d test-db
docker compose -f docker-compose.test.yml run --rm --entrypoint sh test-runner -c "alembic upgrade head && alembic current && alembic heads"
```

`alembic current` harus menunjukkan revision terbaru dan `alembic heads` harus menunjukkan satu head, kecuali proyek memang sengaja memakai beberapa head yang dikelola.

### 15.2 Buat file test otomatis `tests/migration/test_migrations.py`

Buat file baru **`tests/migration/test_migrations.py`** agar pytest memeriksa secara otomatis bahwa: - tabel `users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `members`, `audit_logs`, dan `member_number_counters` tersedia; - tabel `admins` sudah dihapus; - role `SUPERADMIN` & `ANGGOTA` serta 3 permission awal tersedia dari seed migration; - migration tidak membuat akun user/member dummy.

``` python
# File: tests/migration/test_migrations.py (file baru)
import pytest
from sqlalchemy import inspect, text
from app.core.database import engine

@pytest.mark.migration
def test_migration_schema_and_rbac_seed_data(db_session):
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())

    expected_tables = {
        "users",
        "roles",
        "permissions",
        "user_roles",
        "role_permissions",
        "members",
        "audit_logs",
        "member_number_counters",
    }
    assert expected_tables.issubset(tables)
    assert "admins" not in tables

    roles = {
        row[0]
        for row in db_session.execute(text("SELECT code FROM roles")).fetchall()
    }
    assert {"SUPERADMIN", "ANGGOTA"}.issubset(roles)

    permissions = {
        row[0]
        for row in db_session.execute(
            text("SELECT code FROM permissions")
        ).fetchall()
    }
    assert {
        "members.view_pending",
        "members.approve",
        "members.reject",
    }.issubset(permissions)

    superadmin_perms = {
        row[0]
        for row in db_session.execute(
            text(
                """
                SELECT p.code
                FROM role_permissions rp
                JOIN roles r ON r.id = rp.role_id
                JOIN permissions p ON p.id = rp.permission_id
                WHERE r.code = 'SUPERADMIN'
                """
            )
        ).fetchall()
    }
    assert {
        "members.view_pending",
        "members.approve",
        "members.reject",
    }.issubset(superadmin_perms)

    user_count = db_session.execute(text("SELECT COUNT(*) FROM users")).scalar()
    member_count = db_session.execute(text("SELECT COUNT(*) FROM members")).scalar()
    assert user_count == 0
    assert member_count == 0
```

### 15.3 Migration test dari database kosong

Untuk menguji ulang migration dari database yang 100% kosong, hapus volume database test lalu jalankan Perintah Utama Docker:

``` bash
docker compose -f docker-compose.test.yml down -v
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from test-runner
```

---

## 16. Test bootstrap SUPERADMIN

Script `scripts/seed_superadmin.py` pada roadmap menggunakan `getpass()` untuk membaca password dari terminal interaktif. Agar bisa diuji oleh `pytest` tanpa menunggu ketikan keyboard, pisahkan logika pembuatan SUPERADMIN ke dalam fungsi `create_superadmin(...)` pada file yang sudah ada (`scripts/seed_superadmin.py`), lalu buat file test baru **`tests/integration/test_seed_superadmin.py`**.

### 16.1 Sesuaikan `scripts/seed_superadmin.py` (edit file yang sudah ada)

``` python
# File: scripts/seed_superadmin.py (edit file yang sudah ada agar fungsi inti terpisah dari getpass)
import os
import sys
from getpass import getpass
from sqlalchemy.orm import Session

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User
from app.models.role import Role, user_roles


def create_superadmin(
    db: Session,
    username: str,
    password: str,
    confirmation: str,
) -> User:
    try:
        existing = db.query(User).filter(User.username == username).first()
        if existing:
            raise RuntimeError(f"Username '{username}' sudah digunakan; bootstrap dibatalkan.")

        role = db.query(Role).filter(Role.code == "SUPERADMIN").first()
        if role is None:
            raise RuntimeError("Role SUPERADMIN tidak ditemukan. Jalankan migration RBAC terlebih dahulu.")

        if len(password) < 12:
            raise ValueError("Password minimal 12 karakter.")
        if password != confirmation:
            raise ValueError("Konfirmasi password tidak cocok.")

        user = User(username=username, hashed_password=hash_password(password))
        db.add(user)
        db.flush()
        db.execute(user_roles.insert().values(user_id=user.id, role_id=role.id))
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        db.rollback()
        raise


def main() -> None:
    db = SessionLocal()
    try:
        password = getpass("Password SUPERADMIN: ")
        confirmation = getpass("Ulangi password: ")
        user = create_superadmin(db, username="admin", password=password, confirmation=confirmation)
        print(f"SUPERADMIN berhasil dibuat dengan user_id: {user.id}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
```

### 16.2 Buat file test `tests/integration/test_seed_superadmin.py`

Buat file baru **`tests/integration/test_seed_superadmin.py`**:

``` python
# File: tests/integration/test_seed_superadmin.py (file baru)
import pytest
from app.models.member import Member
from app.models.role import Role, user_roles
from scripts.seed_superadmin import create_superadmin

@pytest.mark.integration
@pytest.mark.bootstrap
def test_create_superadmin_success(db_session):
    user = create_superadmin(
        db_session,
        username="admin-bootstrap",
        password="SuperStrongPassword123!",
        confirmation="SuperStrongPassword123!",
    )

    assert user.id is not None
    assert user.hashed_password != "SuperStrongPassword123!"

    superadmin_role = db_session.query(Role).filter(Role.code == "SUPERADMIN").one()
    link = db_session.execute(
        user_roles.select().where(
            user_roles.c.user_id == user.id,
            user_roles.c.role_id == superadmin_role.id,
        )
    ).first()
    assert link is not None
    assert db_session.query(Member).count() == 0

@pytest.mark.integration
@pytest.mark.bootstrap
def test_create_superadmin_rejects_duplicate_username(db_session):
    create_superadmin(
        db_session,
        username="admin-dup",
        password="SuperStrongPassword123!",
        confirmation="SuperStrongPassword123!",
    )

    with pytest.raises(RuntimeError, match="sudah digunakan"):
        create_superadmin(
            db_session,
            username="admin-dup",
            password="SuperStrongPassword123!",
            confirmation="SuperStrongPassword123!",
        )

@pytest.mark.integration
@pytest.mark.bootstrap
def test_create_superadmin_validates_password(db_session):
    # Password kurang dari 12 karakter
    with pytest.raises(ValueError, match="minimal 12 karakter"):
        create_superadmin(
            db_session,
            username="admin-short-pw",
            password="pendek123",
            confirmation="pendek123",
        )

    # Konfirmasi password tidak cocok
    with pytest.raises(ValueError, match="tidak cocok"):
        create_superadmin(
            db_session,
            username="admin-mismatch-pw",
            password="SuperStrongPassword123!",
            confirmation="BerbedaPassword123!",
        )
```

Jangan menjalankan bootstrap terhadap Supabase saat menjalankan test otomatis.

---

## 17. Cara menjalankan automated test di Docker (Panduan Pemula)

Semua perintah di bagian ini dijalankan di terminal pada **folder root proyek** (`koperasi-full/`), yaitu folder yang sejajar dengan file `docker-compose.test.yml` dan `Dockerfile.test`. Pastikan aplikasi **Docker Desktop** sudah terbuka dan menyala.

**Kamu TIDAK perlu menjalankan semua perintah di bawah ini secara berurutan.** Bagian ini dibagi menjadi dua: **Perintah Utama** (cukup 1 perintah untuk sehari-hari) dan **Perintah Tambahan** (hanya dipakai saat sedang *debugging* test tertentu atau setelah selesai bekerja).

### 17.1 Perintah Utama: Jalankan seluruh test sekaligus (Cukup 1 perintah ini!)

Untuk menjalankan seluruh rangkaian test dari awal hingga akhir, kamu **cukup menjalankan satu perintah ini saja**:

``` bash
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from test-runner
```

**Apa yang sebenarnya dilakukan oleh 1 perintah panjang ini di balik layar?**

1. `-f docker-compose.test.yml`: memberi tahu Docker agar membaca file konfigurasi test kita.
2. `up --build`: membuat ulang image `test-runner` (jika ada perubahan kode di proyekmu) dan menyalakan dua container (`test-db` dan `test-runner`).
3. Docker otomatis menunggu `test-db` siap menerima koneksi (`condition: service_healthy`).
4. Container `test-runner` otomatis mengecek keamanan `DATABASE_URL`, menjalankan `alembic upgrade head`, lalu menjalankan `pytest -q`.
5. `--abort-on-container-exit`: begitu `pytest` selesai, Docker otomatis mematikan container `test-db` juga agar tidak menyala terus di latar belakang.
6. `--exit-code-from test-runner`: terminal akan menampilkan kode status `0` jika semua test lulus, atau kode error jika ada yang gagal.

**Kapan dipakai?** Setiap kali kamu selesai menulis kode baru atau menambah file test baru, cukup jalankan perintah ini.

---

### 17.2 Perintah Tambahan (Hanya dipakai saat kondisi tertentu)

Perintah-perintah di bawah ini **bukan** urutan langkah yang wajib dijalankan satu per satu. Gunakan hanya sesuai kebutuhanmu:

#### Kondisi A: Kamu tidak mengubah kode aplikasi/test dan hanya ingin menjalankan ulang `pytest` dengan cepat (tanpa `--build`)

Jika sebelumnya kamu sudah pernah menjalankan Perintah Utama (17.1) dan tidak ada perubahan kode/dependensi yang perlu di-build ulang, jalankan:

``` bash
docker compose -f docker-compose.test.yml run --rm test-runner
```

*(Flag `--rm` memastikan container sementara langsung dihapus setelah `pytest` selesai agar tidak menumpuk sampah container di Docker Desktop).*

#### Kondisi B: Satu test gagal, dan kamu ingin menjalankan 1 folder atau 1 file test saja agar lebih cepat

Saat memperbaiki bug, menjalankan seluruh test bisa memakan waktu. Kamu bisa menjalankan test tertentu saja dengan cara:

1. Nyalakan database test di latar belakang (`-d` artinya *detached* / jalan di background):

   ``` bash
   docker compose -f docker-compose.test.yml up -d test-db
   ```
2. Jalankan hanya folder test yang diinginkan (pilih salah satu):

   ``` bash
   # Hanya test RBAC & permission (1 file)
   docker compose -f docker-compose.test.yml run --rm --entrypoint pytest test-runner -q tests/integration/test_rbac_permissions.py
   
   # Hanya kelompok integration test
   docker compose -f docker-compose.test.yml run --rm --entrypoint pytest test-runner -q tests/integration
   
   # Hanya kelompok API test
   docker compose -f docker-compose.test.yml run --rm --entrypoint pytest test-runner -q tests/api
   ```

   *(Flag `--entrypoint pytest` digunakan agar Docker langsung menjalankan `pytest` pada file pilihanmu tanpa mengulang perintah `alembic upgrade head` dari awal).*

#### Kondisi C: Kamu ingin melihat laporan Coverage (baris kode mana saja yang belum tersentuh test)

``` bash
docker compose -f docker-compose.test.yml run --rm --entrypoint pytest test-runner \
  --cov=app \
  --cov-report=term-missing \
  --cov-report=html
```

Coverage bukan satu-satunya ukuran kualitas. Test harus memeriksa perilaku dan aturan bisnis, bukan sekadar membuat baris kode dieksekusi.

#### Kondisi D: Kamu sudah selesai bekerja dan ingin membersihkan container / mereset database test ke kosong

* **Matikan container saja** (data tabel di volume tetap tersimpan untuk run berikutnya):

  ``` bash
  docker compose -f docker-compose.test.yml down
  ```
* **Matikan container DAN hapus total database `koperasi_test`** (gunakan ini jika kamu baru mengubah file migration Alembic dan ingin menguji migration dari database yang 100% kosong):

  ``` bash
  docker compose -f docker-compose.test.yml down -v
  ```

  *(Flag `-v` menghapus volume `koperasi_test_data`. Saat Perintah Utama 17.1 dijalankan lagi nanti, PostgreSQL akan dibuat ulang dari nol dan menjalankan seluruh migration dari awal).*

---

## 18. Checklist kelulusan Fase 2 Bagian A

Gunakan checklist ini sebelum menyatakan testing selesai.

### Infrastruktur test

* \[ \] PostgreSQL test berjalan di Docker.
* \[ \] Container menunggu healthcheck database.
* \[ \] `APP_ENV=test` wajib aktif.
* \[ \] `DATABASE_URL` divalidasi agar hanya menunjuk `koperasi_test`.
* \[ \] Test tidak dapat terhubung ke Supabase.
* \[ \] Alembic dapat membangun schema dari database kosong.

### RBAC dan autentikasi

* \[ \] Login berhasil menghasilkan bearer token.
* \[ \] Username salah dan password salah memberikan error generik yang sama.
* \[ \] Token tidak valid ditolak.
* \[ \] Request tanpa token ditolak.
* \[ \] User dengan permission yang tepat diizinkan.
* \[ \] User tanpa permission menerima `403`.
* \[ \] Permission approve tidak otomatis memberikan permission reject.
* \[ \] Permission view pending tidak otomatis memberikan permission approve.

### Keanggotaan

* \[ \] Pendaftaran anggota membuat `User`, `Member` (`PENDING`), dan role `ANGGOTA` secara atomik.
* \[ \] Approve mengubah `PENDING` menjadi `ACTIVE`.
* \[ \] Reject mengubah `PENDING` menjadi `REJECTED`.
* \[ \] Anggota yang sudah diproses tidak dapat diproses ulang.
* \[ \] Anggota tidak ditemukan menghasilkan error yang sesuai.
* \[ \] Approve membuat nomor anggota.
* \[ \] Setiap approve/reject mencatat actor, action, entity, entity_id, old_value, dan new_value.
* \[ \] Kegagalan audit membatalkan perubahan status.
* \[ \] ENUM menolak nilai status yang tidak dikenal.
* \[ \] Soft delete mengisi `deleted_at`, bukan menghapus row.
* \[ \] Semua query baca mengecualikan anggota yang soft-deleted.

### Concurrency dan migration

* \[ \] Dua approval paralel menghasilkan nomor anggota berbeda.
* \[ \] Kondisi counter tahun pertama (row belum ada) juga diuji.
* \[ \] Foreign key dan unique constraint bekerja.
* \[ \] Migration tidak membuat akun/member dummy.
* \[ \] Seed role/permission tidak menghasilkan duplikasi saat strategi migration dijalankan sesuai desain.
* \[ \] Bootstrap membuat SUPERADMIN secara eksplisit dan tidak membuat Member.
* \[ \] Test dapat dijalankan berulang kali dari kondisi database test bersih.

---

## 19. Urutan implementasi yang disarankan

Agar junior developer tidak mengerjakan semuanya sekaligus, ikuti urutan berikut:

 1. **Install Docker Desktop** dan pastikan berstatus *Engine running*.
 2. **Install dependensi test** di `venv` lalu update `requirements.txt` dengan `pip freeze > requirements.txt`.
 3. **Buat `Dockerfile.test` dan `docker-compose.test.yml`**, lalu uji koneksi container `koperasi_test`.
 4. **Pastikan `alembic/env.py` meng-import seluruh model Fase 2** dan jalankan test migration di database kosong.
 5. **Buat `pytest.ini` dan `tests/conftest.py`**. Pastikan satu test sederhana dapat memakai session database test.
 6. **Test login dan RBAC.** Mulai dari 401, 403, dan akses yang diizinkan.
 7. **Test pendaftaran & approve/reject.** Periksa status dan audit log di database.
 8. **Test ENUM dan soft delete.** Pastikan aturan database serta repository benar.
 9. **Test nomor anggota.** Mulai dari increment biasa, lanjut ke dua session paralel dan kondisi counter belum ada.
10. **Test API end-to-end.** Pastikan dependency, router, service, dan database terhubung benar.
11. **Test bootstrap dan migration.** Pastikan data awal sesuai aturan roadmap.
12. **Jalankan seluruh suite dan coverage.** Perbaiki test yang gagal; jangan menghapus assertion hanya agar suite hijau.
13. **Tambahkan CI.** Jalankan test Docker pada setiap push/pull request setelah workflow lokal stabil.

---

## 20. Integrasi CI GitHub Actions (opsional setelah lokal stabil)

Buat `.github/workflows/tests.yml`:

``` yaml
name: Automated Tests

on:
  push:
    branches: [main, develop]
  pull_request:
    branches: [main, develop]

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Set up Docker Buildx
        uses: docker/setup-buildx-action@v3

      - name: Run automated tests
        run: |
          docker compose -f docker-compose.test.yml up \
            --build \
            --abort-on-container-exit \
            --exit-code-from test-runner

      - name: Stop containers
        if: always()
        run: |
          docker compose -f docker-compose.test.yml down -v
```

Untuk repository dengan kebijakan supply-chain yang ketat, pin GitHub Actions ke commit SHA yang telah diverifikasi, bukan hanya tag versi.

CI hanya menggunakan database PostgreSQL ephemeral di runner. Jangan menambahkan secret Supabase ke job test ini.

---

## 21. Hal yang harus disesuaikan dengan kode aktual

Dokumen roadmap menetapkan domain dan contoh implementasi, tetapi beberapa detail implementasi belum ditentukan sepenuhnya. Sebelum menyalin test, verifikasi:

1. Field wajib pada model `Member` selain `user_id`, `status`, dan `deleted_at`.
2. Prefix router sebenarnya untuk endpoint `/members`.
3. Signature `create_access_token`, `hash_password`, dan `verify_password`.
4. Apakah service mengelola `commit/rollback` sendiri atau transaksi dikelola oleh layer pemanggil.
5. Nama fungsi soft delete dan fungsi listing di `member_service.py` / `member_repository.py`.
6. Format response Pydantic untuk `MemberOut`.
7. Apakah `alembic/env.py` sudah mengimpor semua model sebelum memakai `Base.metadata`.
8. Strategi penanganan race saat row counter untuk tahun berjalan belum tersedia.
9. Apakah seluruh endpoint memakai dependency `get_db` yang sama sehingga override fixture berlaku.

Jika satu detail belum ada di kode, jangan membuat test yang mengasumsikan fitur tersebut sudah selesai. Implementasikan kontrak pada roadmap terlebih dahulu, kemudian tambahkan test-nya.

---

## 22. Definisi selesai

Fase 2 Bagian A dinyatakan memiliki automated test yang layak ketika:

* seluruh migration dapat dijalankan dari database PostgreSQL kosong;
* seluruh test unit, integration, dan API lulus di Docker;
* pengujian permission membuktikan pemisahan akses per aksi;
* approve/reject dan audit log terbukti konsisten dalam transaksi;
* soft delete tidak menghilangkan row dan tidak membocorkan data ke query baca;
* concurrency test membuktikan nomor anggota tidak kembar, termasuk saat counter awal belum tersedia;
* test tidak menggunakan atau mengubah database Supabase;
* satu perintah Docker dapat menjalankan seluruh suite dan memberikan exit code yang benar.

**Prinsip akhirnya:** test yang baik bukan test yang selalu hijau, melainkan test yang akan menjadi merah ketika aturan bisnis atau keamanan benar-benar dilanggar.

## 23. Catatan Pengujian yang Belum Dilengkapi (Backlog Test)

Beberapa skenario dan file pengujian di bawah ini belum memiliki contoh implementasi kode pada panduan dasar, tetapi disarankan untuk ditambahkan pada iterasi berikutnya agar cakupan (*coverage*) dan ketahanan sistem lebih menyeluruh:

1. **Unit Test Terisolasi tanpa Database (`tests/unit/`)**
   * `tests/unit/test_auth_service.py`: Menguji logika `authenticate_user` (kecocokan hash password dan `ValueError` saat user tidak ditemukan/password salah) dengan *mock* `user_repository` dan `verify_password`.
   * `tests/unit/test_member_service.py`: Menguji cabang validasi `approve_member` dan `reject_member` secara terisolasi menggunakan *mock* `member_repository` (misalnya kasus anggota tidak ditemukan dan status bukan `PENDING`).
   * `tests/unit/test_member_number.py`: Menguji format string `generate_member_number` (`UB{tahun}-{nomor:03d}`, termasuk *zero-padding* 3 digit seperti `001` hingga `120`) dengan *mock* counter dan `datetime`.

2. **Alur Pendaftaran Anggota (`tests/api/test_member_api.py` & `tests/integration/test_member_approval.py`)**
   * Pengujian end-to-end `POST /members/register` yang memastikan pembuatan `User`, profil `Member` berstatus `PENDING`, dan relasi role `ANGGOTA` berjalan dalam satu transaksi atomik.
   * Penolakan pendaftaran jika `identity_number` atau `username` sudah terdaftar, serta *rollback* transaksi jika salah satu tahap penyimpanan gagal.

3. **Edge-Case Concurrency Approval Penuh(`tests/integration/test_member_number_concurrency.py`)**
   * Menjalankan dua panggilan `approve_member` secara paralel (dua session database berbeda) pada dua anggota `PENDING` yang berbeda, lalu memverifikasi bahwa keduanya menjadi `ACTIVE`, mendapat `member_number` unik tanpa bentrok, dan masing-masing memiliki entri `audit_logs` `APPROVE`.

4. **Edge-Case Token & Otentikasi Lanjutan (`tests/api/test_auth_api.py`)**
   * Pengujian token JWT yang sudah kedaluwarsa (*expired token*) ditolak dengan status `401`.
   * Pengujian konsistensi login/otorisasi jika user atau anggota terkait memiliki `deleted_at IS NOT NULL` (anggota yang sudah di-*soft delete* tidak dapat mengakses sistem).