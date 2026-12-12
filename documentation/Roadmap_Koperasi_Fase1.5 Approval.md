# Roadmap Koperasi — Fase 1.5: Alur Approval Admin & Keamanan Tipe Data

## 1. Tujuan Fase Ini

Fase ini melengkapi dua kekurangan yang teridentifikasi saat audit Fase 1:

1. **Alur approval anggota belum pernah dibangun** — padahal disebut eksplisit sebagai tujuan Fase 1 ("calon anggota mendaftar → admin menyetujui/menolak → dapat nomor anggota"). Termasuk di dalamnya: cara membuat akun admin itu sendiri, karena sebelum ini tidak ada satupun cara untuk membuatnya.
2. **`savings_type` dan `transaction_type` masih `str` polos**, rawan typo (`"pokok"` huruf kecil, `"POKOKK"` salah ketik) yang akan tersimpan diam-diam sebagai kategori baru tanpa ada yang menolaknya.

Fase ini TIDAK mengubah struktur folder dasar dari Fase 1 — hanya menambah file baru dan menambah isi beberapa file yang sudah ada, mengikuti pola yang sama persis (`models/`, `schemas/`, `repositories/`, `services/`, `routers/`).

> **Catatan:** `git init` sudah kamu lakukan sendiri sebelum fase ini — bagus, itu tepat waktunya. Sebelum mulai mengerjakan isi dokumen ini, commit dulu kondisi Fase 1 yang sudah jalan sebagai titik aman, supaya kalau ada langkah di sini yang bikin bingung, kamu punya versi kerja untuk kembali.

## 2. Kenapa Fase 1.5, Bukan Langsung ke Fase 2?

Karena RBAC sungguhan (`users`/`roles`/`permissions`) adalah pekerjaan Fase 2 — tapi approval anggota adalah bagian dari definisi "selesai" Fase 1 itu sendiri. Kalau langsung loncat ke Fase 2 tanpa menyelesaikan ini, migrasi RBAC di sana akan memindahkan data anggota yang secara bisnis belum pernah benar-benar "disetujui".

Prinsip yang dipegang di fase ini sama dengan diskusi kita sebelumnya: **satu peran admin polos, tanpa percabangan Pengurus/Approval/Superadmin.** Desain multi-role yang sesungguhnya adalah pekerjaan Fase 2 — membangunnya sekarang berarti membangun sesuatu yang akan dibongkar total, bukan diperluas.

## 3. Pembuatan Akun Admin (Lewat Script, Bukan API)

Sengaja **tidak** dibuat sebagai endpoint publik (`POST /admin/register`). Kalau endpoint itu terbuka, siapa pun bisa membuat dirinya jadi admin; kalau dilindungi "hanya admin yang boleh membuat admin baru", kamu kembali ke masalah RBAC mini yang dibahas di bagian 2. Untuk kebutuhan satu admin di tahap belajar ini, script sekali-jalan sudah cukup dan lebih jujur soal keterbatasannya.

```python
# scripts/create_admin.py — dijalankan manual dari terminal, BUKAN endpoint API
import os, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# baris di atas wajib ada SEBELUM import "app" — tanpa ini, Python mencari
# modul "app" relatif ke lokasi file ini (scripts/), bukan ke root project,
# dan akan gagal dengan ModuleNotFoundError: No module named 'app'.

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.admin import Admin

db = SessionLocal()
admin = Admin(username="admin", hashed_password=hash_password("ganti_ini"))
db.add(admin)
db.commit()
print(f"Admin dibuat dengan id: {admin.id}")
db.close()
```

Jalankan dari root folder project:

```bash
python scripts/create_admin.py
```

Ganti `"admin"` dan `"ganti_ini"` dengan username/password pilihanmu sebelum menjalankan. Folder `scripts/` ini baru, taruh sejajar dengan `app/` (lihat struktur lengkap di bagian 9).

## 4. Login Admin

**Tambahan di `app/schemas/auth.py`** (file sudah ada dari Fase 1, tinggal ditambah):

```python
class AdminLoginRequest(BaseModel):
    username: str
    password: str
```

`LoginResponse` yang sudah ada di file yang sama dipakai ulang — bentuk responsnya sama (`access_token`, `token_type`), tidak perlu dibuat baru.

**Repository baru — `app/repositories/admin_repository.py`:**

```python
from sqlalchemy.orm import Session
from app.models.admin import Admin

def get_by_username(db: Session, username: str) -> Admin | None:
    return db.query(Admin).filter(Admin.username == username).first()
```

**Service baru — `app/services/admin_service.py`:**

```python
from sqlalchemy.orm import Session
from app.core.security import verify_password
from app.models.admin import Admin
from app.repositories import admin_repository

def authenticate_admin(db: Session, username: str, password: str) -> Admin:
    admin = admin_repository.get_by_username(db, username)
    if not admin or not verify_password(password, admin.hashed_password):
        raise ValueError("Username atau password salah")
    return admin
```

> **Catatan konsistensi (bukan untuk diubah di Fase 1, cuma pengamatan):** Kalau kamu lihat lagi `routers/auth.py` di Fase 1, endpoint login member sebenarnya memanggil `member_repository` LANGSUNG dari router, melompati service — inkonsisten dengan aturan "router tidak pernah memanggil repository langsung" yang sudah kita tetapkan. Di Fase 1.5 ini, login admin dibangun dengan BENAR lewat `admin_service`, seperti contoh di atas. Saya tidak mengubah file Fase 1 sesuai permintaanmu, tapi kalau nanti kamu refactor sendiri, `routers/auth.py` sebaiknya juga dirapikan memakai pola yang sama.

## 5. Melindungi Endpoint Admin (Dependency Sederhana, Bukan RBAC Penuh)

Endpoint approval harus dilindungi — tidak boleh dipanggil oleh sembarang orang, cuma admin yang sudah login. Caranya: buat satu dependency yang mengecek token JWT dan memastikan itu token admin, bukan token member.

**Tambahan di `app/core/security.py`** (file sudah ada dari Fase 1 Langkah 8, tinggal ditambah):

```python
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError

bearer_scheme = HTTPBearer()

def get_current_admin_id(credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme)) -> int:
    token = credentials.credentials
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=["HS256"])
        subject = payload.get("sub", "")
    except JWTError:
        raise HTTPException(status_code=401, detail="Token tidak valid")
    if not subject.startswith("admin:"):
        raise HTTPException(status_code=403, detail="Hanya admin yang boleh mengakses endpoint ini")
    return int(subject.split(":")[1])
```

> **Perbaikan:** Versi sebelumnya pakai `OAuth2PasswordBearer`, yang mengasumsikan endpoint login menerima form data (`username`/`password` form-encoded) — padahal `/admin/login` kita menerima JSON (`AdminLoginRequest`). Akibatnya tombol **Authorize** di Swagger UI tidak cocok dengan endpoint login kita, dan kalau dicoba akan selalu gagal/`Unauthorized` walau token sudah benar. `HTTPBearer` lebih tepat untuk kasus ini: dia cuma mengecek header `Authorization: Bearer <token>` apa adanya, tanpa mengasumsikan bentuk endpoint login tertentu — dan di Swagger UI, skema ini menampilkan kotak isian token polos, bukan form username/password.

Triknya ada di `subject`: saat admin login, token dibuat dengan `create_access_token(subject=f"admin:{admin.id}")` (bukan cuma `str(admin.id)` seperti member) — jadi dari isi token saja sudah bisa dibedakan ini token admin atau token member, tanpa perlu tabel role terpisah. Ini **bukan RBAC**, cuma pembeda sederhana yang cukup untuk kebutuhan satu peran admin polos di fase ini — jangan dikembangkan lebih jauh dari ini (misal menambah banyak prefix untuk banyak role); itu pekerjaan Fase 2 dengan desain yang benar.

## 6. Router Admin: Login, List Pending, Approve, Reject

**Tambahan di `app/repositories/member_repository.py`** (file sudah ada, tinggal ditambah):

```python
def list_by_status(db: Session, status: str) -> list[Member]:
    return db.query(Member).filter(Member.status == status).all()

def get_by_id(db: Session, member_id: int) -> Member | None:
    return db.query(Member).filter(Member.id == member_id).first()
```

**Tambahan di `app/services/member_service.py`** (file sudah ada, tinggal ditambah):

```python
from datetime import datetime

def list_pending_members(db: Session) -> list[Member]:
    return member_repository.list_by_status(db, "PENDING")

def generate_member_number(db: Session) -> str:
    year = datetime.utcnow().year
    count = len(member_repository.list_by_status(db, "ACTIVE")) + 1
    return f"UB{year}-{count:03d}"

def approve_member(db: Session, member_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if not member:
        raise ValueError("Anggota tidak ditemukan")
    if member.status != "PENDING":
        raise ValueError("Anggota ini sudah diproses sebelumnya")
    member.member_number = generate_member_number(db)
    member.status = "ACTIVE"
    db.commit()
    db.refresh(member)
    return member

def reject_member(db: Session, member_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if not member:
        raise ValueError("Anggota tidak ditemukan")
    if member.status != "PENDING":
        raise ValueError("Anggota ini sudah diproses sebelumnya")
    member.status = "REJECTED"
    db.commit()
    db.refresh(member)
    return member
```

> **Batasan yang disadari sejak awal, bukan bug tersembunyi:** `generate_member_number` menghitung `count+1` dari jumlah anggota `ACTIVE` — kalau dua admin menekan "approve" di waktu yang nyaris bersamaan, keduanya bisa saja membaca `count` yang sama dan menghasilkan `member_number` kembar. Untuk skala testing satu admin di fase ini, risiko ini bisa diabaikan. Ini masalah yang sama persis dengan "dua transaksi mengunci akun secara bersamaan" yang nanti kamu pelajari solusinya (row locking) saat membangun ledger di Fase Advanced — disebutkan di sini supaya kamu tahu ini bukan terlewat, tapi sengaja ditunda sampai ada alat yang tepat (row locking) untuk menyelesaikannya dengan benar.

**Router baru — `app/routers/admin.py`:**

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import create_access_token, get_current_admin_id
from app.schemas.auth import AdminLoginRequest, LoginResponse
from app.schemas.member import MemberOut
from app.services import admin_service, member_service

router = APIRouter(prefix="/admin", tags=["admin"])

@router.post("/login", response_model=LoginResponse)
def login(data: AdminLoginRequest, db: Session = Depends(get_db)):
    try:
        admin = admin_service.authenticate_admin(db, data.username, data.password)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    token = create_access_token(subject=f"admin:{admin.id}")
    return LoginResponse(access_token=token)

@router.get("/members/pending", response_model=list[MemberOut])
def list_pending(db: Session = Depends(get_db), admin_id: int = Depends(get_current_admin_id)):
    return member_service.list_pending_members(db)

@router.post("/members/{member_id}/approve", response_model=MemberOut)
def approve(member_id: int, db: Session = Depends(get_db), admin_id: int = Depends(get_current_admin_id)):
    try:
        return member_service.approve_member(db, member_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/members/{member_id}/reject", response_model=MemberOut)
def reject(member_id: int, db: Session = Depends(get_db), admin_id: int = Depends(get_current_admin_id)):
    try:
        return member_service.reject_member(db, member_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
```

**Daftarkan router baru di `app/main.py`** (tambahkan satu baris ke file yang sudah ada):

```python
from app.routers import admin  # tambahan

app.include_router(admin.router)  # tambahan
```

## 7. Mencegah Typo pada `savings_type` dan `transaction_type`

Solusinya: ganti `str` polos dengan `Enum` Python, dipakai di model (level database) DAN schema (level validasi request) sekaligus — supaya typo ditolak di DUA lapis, bukan cuma satu.

**File baru — `app/models/enums.py`** (ditaruh terpisah dari `models/savings.py`, supaya bisa diimpor baik oleh model maupun schema tanpa membuat schema bergantung pada detail SQLAlchemy):

```python
import enum

class SavingsType(str, enum.Enum):
    POKOK = "POKOK"
    WAJIB = "WAJIB"
    SUKARELA = "SUKARELA"

class TransactionType(str, enum.Enum):
    DEPOSIT = "DEPOSIT"
    WITHDRAWAL = "WITHDRAWAL"
```

**`app/models/savings.py` — diubah** (ganti isi lama dengan ini):

```python
from sqlalchemy import Column, Integer, Numeric, DateTime, ForeignKey
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.sql import func
from app.core.database import Base
from app.models.enums import SavingsType, TransactionType

class SavingsRecord(Base):
    __tablename__ = "savings_records"

    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    savings_type = Column(SQLEnum(SavingsType, name="savings_type_enum"), nullable=False)
    transaction_type = Column(SQLEnum(TransactionType, name="transaction_type_enum"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
```

**`app/schemas/savings.py` — diubah:**

```python
from pydantic import BaseModel
from app.models.enums import SavingsType

class SavingsRequest(BaseModel):
    member_id: int
    savings_type: SavingsType
    amount: float

class BalanceResponse(BaseModel):
    member_id: int
    savings_type: SavingsType
    balance: float
```

**`app/repositories/savings_repository.py` — diubah** (pakai enum, bukan string literal):

```python
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.savings import SavingsRecord
from app.models.enums import SavingsType, TransactionType

def create(db: Session, record: SavingsRecord) -> SavingsRecord:
    db.add(record)
    db.commit()
    db.refresh(record)
    return record

def get_balance(db: Session, member_id: int, savings_type: SavingsType) -> float:
    deposits = db.query(func.coalesce(func.sum(SavingsRecord.amount), 0)).filter(
        SavingsRecord.member_id == member_id,
        SavingsRecord.savings_type == savings_type,
        SavingsRecord.transaction_type == TransactionType.DEPOSIT,
    ).scalar()
    withdrawals = db.query(func.coalesce(func.sum(SavingsRecord.amount), 0)).filter(
        SavingsRecord.member_id == member_id,
        SavingsRecord.savings_type == savings_type,
        SavingsRecord.transaction_type == TransactionType.WITHDRAWAL,
    ).scalar()
    return float(deposits - withdrawals)
```

**`app/services/savings_service.py` — diubah:**

```python
from sqlalchemy.orm import Session
from app.models.savings import SavingsRecord
from app.models.enums import SavingsType, TransactionType
from app.repositories import savings_repository

def deposit(db: Session, member_id: int, savings_type: SavingsType, amount: float) -> SavingsRecord:
    record = SavingsRecord(
        member_id=member_id, savings_type=savings_type,
        transaction_type=TransactionType.DEPOSIT, amount=amount,
    )
    return savings_repository.create(db, record)

def withdraw(db: Session, member_id: int, savings_type: SavingsType, amount: float) -> SavingsRecord:
    if savings_type == SavingsType.WAJIB:
        raise ValueError("Simpanan wajib tidak bisa ditarik")
    balance = savings_repository.get_balance(db, member_id, savings_type)
    if amount > balance:
        raise ValueError("Saldo tidak mencukupi")
    record = SavingsRecord(
        member_id=member_id, savings_type=savings_type,
        transaction_type=TransactionType.WITHDRAWAL, amount=amount,
    )
    return savings_repository.create(db, record)

def get_balance(db: Session, member_id: int, savings_type: SavingsType) -> float:
    return savings_repository.get_balance(db, member_id, savings_type)
```

**`app/routers/savings.py` — hanya perlu ganti tipe parameter di `get_balance`:**

```python
from app.models.enums import SavingsType
# ... import lain tetap sama ...

@router.get("/balance", response_model=BalanceResponse)
def get_balance(member_id: int, savings_type: SavingsType, db: Session = Depends(get_db)):
    balance = savings_service.get_balance(db, member_id, savings_type)
    return BalanceResponse(member_id=member_id, savings_type=savings_type, balance=balance)
```

**Bonus yang langsung terasa:** di Swagger UI, field `savings_type` sekarang muncul sebagai **dropdown** berisi tiga pilihan (`POKOK`/`WAJIB`/`SUKARELA`), bukan kotak teks bebas — baik di `POST /savings/deposit`, `POST /savings/withdraw`, maupun `GET /savings/balance`. Kirim nilai di luar tiga itu (mis. `"pokok"` huruf kecil) akan langsung ditolak dengan `422 Validation Error` SEBELUM masuk ke service — typo tidak akan pernah tersimpan diam-diam sebagai kategori baru.

## 8. Migration: Mengubah Kolom dari `VARCHAR` ke `ENUM` di Supabase

Ini migration yang agak berbeda dari biasanya — mengubah TIPE kolom yang sudah ada isinya, bukan cuma menambah kolom baru. Alembic autogenerate sering tidak menangani perubahan tipe ini dengan benar, jadi migration-nya ditulis manual.

**Langkah pertama — cek data lama dulu, SEBELUM migration.** Buka Supabase SQL Editor, jalankan:

```sql
SELECT DISTINCT savings_type FROM savings_records;
SELECT DISTINCT transaction_type FROM savings_records;
```

Pastikan hasilnya cuma berisi `POKOK`/`WAJIB`/`SUKARELA` dan `DEPOSIT`/`WITHDRAWAL` — tidak ada typo atau huruf kecil nyasar dari percobaan testing-mu sebelumnya. Kalau ada yang aneh, bersihkan dulu datanya (`UPDATE` manual atau hapus baris percobaan) sebelum lanjut — migration di bawah akan GAGAL kalau ada nilai yang tidak bisa dikonversi ke enum baru.

**Buat file migration kosong:**

```bash
alembic revision -m "convert savings_type and transaction_type to enum"
```

**Isi fungsi `upgrade()` di file yang baru dibuat** (di `alembic/versions/`):

```python
import sqlalchemy as sa
from alembic import op

def upgrade():
    savings_type_enum = sa.Enum("POKOK", "WAJIB", "SUKARELA", name="savings_type_enum")
    transaction_type_enum = sa.Enum("DEPOSIT", "WITHDRAWAL", name="transaction_type_enum")
    savings_type_enum.create(op.get_bind(), checkfirst=True)
    transaction_type_enum.create(op.get_bind(), checkfirst=True)

    op.execute(
        "ALTER TABLE savings_records ALTER COLUMN savings_type TYPE savings_type_enum "
        "USING savings_type::savings_type_enum"
    )
    op.execute(
        "ALTER TABLE savings_records ALTER COLUMN transaction_type TYPE transaction_type_enum "
        "USING transaction_type::transaction_type_enum"
    )
```

Lalu jalankan seperti biasa:

```bash
alembic upgrade head
```

Dua hal yang perlu kamu pahami dari migration ini:

- **`USING savings_type::savings_type_enum`** — ini sintaks PostgreSQL untuk mengonversi nilai kolom lama (teks) ke tipe baru (enum) baris per baris. Tanpa `USING`, PostgreSQL tidak tahu cara mengubah data yang sudah ada, dan migration akan gagal.
- Migration ini juga perlu dijalankan untuk tabel `admins` dan `members` kalau kamu mengikuti Langkah 6 (approval) di atas — tapi karena `status` di `Member` tetap `String` polos di dokumen ini (sengaja, lihat catatan di bagian 9), tidak ada migration tambahan untuk itu.

## 9. Kenapa `Member.status` Tidak Ikut Dijadikan Enum di Fase Ini

Supaya kamu tidak bertanya-tanya kenapa cuma `savings_type`/`transaction_type` yang diperbaiki: `status` pada `Member` (`PENDING`/`ACTIVE`/`REJECTED`) punya risiko typo yang sama persis. Ini sengaja ditunda, BUKAN kelupaan — `status` akan ikut dirombak total saat RBAC dan alur keanggotaan didesain ulang di Fase 2, jadi memperbaikinya dua kali (sekarang dan nanti) cuma kerja ganda. `savings_type`/`transaction_type` diperbaiki sekarang karena keduanya TIDAK akan dirombak strukturnya di Fase 2 — cuma dipindahkan ke tabel `ledger_entries`, isinya tetap sama.

## 10. Struktur Folder (Tambahan dari Fase 1, Bukan Pengganti)

```
koperasi-prototype/
├── scripts/
│   └── create_admin.py          # 🆕 script sekali-jalan, bukan endpoint
├── app/
│   ├── core/
│   │   └── security.py          # + get_current_admin_id
│   ├── models/
│   │   ├── enums.py             # 🆕 SavingsType, TransactionType
│   │   └── savings.py           # diubah: pakai SQLEnum
│   ├── schemas/
│   │   ├── auth.py              # + AdminLoginRequest
│   │   └── savings.py           # diubah: pakai SavingsType
│   ├── repositories/
│   │   ├── admin_repository.py  # 🆕
│   │   ├── member_repository.py # + list_by_status, get_by_id
│   │   └── savings_repository.py # diubah: pakai enum
│   ├── services/
│   │   ├── admin_service.py     # 🆕
│   │   ├── member_service.py    # + list_pending_members, approve_member, reject_member
│   │   └── savings_service.py   # diubah: pakai enum
│   ├── routers/
│   │   └── admin.py             # 🆕
│   └── main.py                  # + daftarkan admin.router
```

## 11. Testing Checklist Fase 1.5

1. `python scripts/create_admin.py` — buat satu akun admin.
2. `POST /admin/login` — pastikan dapat `access_token`. **Salin isi `access_token` ini (tanpa tanda kutip)**, dipakai di langkah 4.
3. `POST /members/register` — daftarkan anggota baru (status `PENDING`).
4. `GET /admin/members/pending`:
   - **Tanpa token** (klik langsung **Try it out → Execute** tanpa login) → harus `401`.
   - **Dengan token admin** → di Swagger UI, klik ikon gembok 🔒 (ada di pojok kanan atas halaman, atau di sebelah kanan nama endpoint ini) → muncul dialog **Available authorizations** dengan satu kotak isian **Value** → tempel `access_token` dari langkah 2 **apa adanya, tanpa menulis kata "Bearer" di depannya** (Swagger otomatis menambahkannya) → klik **Authorize**, lalu **Close**. Baru setelah itu klik **Try it out → Execute** di endpoint ini, dan seharusnya muncul daftar anggota dari langkah 3.
   - Kalau masih `401`/`403` setelah authorize, cek dua hal: (a) token belum kedaluwarsa (default 30 menit, dari `access_token_expire_minutes` di `config.py` — kalau sudah lewat, login ulang di langkah 2 untuk dapat token baru), (b) kamu login lewat `/admin/login` (bukan `/auth/login` milik member) — token member tidak akan lolos cek `subject.startswith("admin:")` di `get_current_admin_id`.
5. `POST /admin/members/{id}/approve` → cek respons: `status` jadi `ACTIVE`, `member_number` terisi (mis. `UB2026-001`).
6. Coba `approve` lagi member yang sama → harus `400` dengan pesan "sudah diproses sebelumnya".
7. Daftarkan anggota kedua, coba `POST /admin/members/{id}/reject` → status jadi `REJECTED`.
8. `POST /savings/deposit` dengan `savings_type: "pokok"` (huruf kecil, sengaja salah) → harus `422 Validation Error`, BUKAN tersimpan sebagai kategori baru. Bandingkan dengan sebelum perubahan ini, di mana nilai salah ketik seperti itu akan lolos begitu saja.
9. Cek di Supabase Table Editor: kolom `savings_type` dan `transaction_type` di tabel `savings_records` sekarang bertipe enum, bukan `varchar` lagi.
