# Roadmap Koperasi — Fase 3.2: Audit Teknis & Perbaikan Cacat (Hasil Saringan Evaluasi Eksternal)

## Catatan Editorial

Dokumen ini adalah **hasil penyaringan** atas `evaluasi-teknis-panduan-perbaikan-sistem-koperasi-ub-app.md` yang diaudit pihak lain. Bukan salinan ulang — setiap temuan di sana sudah dicocokkan terhadap roadmap Fase 1 s/d 3.1 yang benar-benar kita kerjakan, lalu dipilah menjadi tiga kelompok:

1. **Valid & harus diprioritaskan** — gap nyata yang belum pernah dibahas di dokumen manapun, atau technical debt yang memang belum dibayar. Inilah isi utama dokumen ini.
2. **Tumpang tindih dengan Fase 3 / 3.1** — sudah didesain dan punya kode acuannya di dokumen yang sudah ada (Decimal, row locking `withdraw`, kepemilikan saldo, dsb). **Diabaikan di sini**, kecuali satu pengecualian: precision `Decimal` di `savings_repository.py` — sebab Fase 3 Langkah 5 cuma eksplisit mengubah **schema** (`app/schemas/savings.py`) ke `Decimal`, sementara **repository** (`get_balance`) disebutkan "tidak berubah, dipakai apa adanya" dari Fase 1.5 — padahal versi Fase 1.5 itu sendiri masih `return float(...)`. Ini lubang nyata yang belum pernah diperintahkan untuk diperbaiki di dokumen manapun, jadi dimasukkan di sini.
3. **Sengaja ditunda (YAGNI)** — pekerjaan besar yang arahnya benar tapi preseden desain kita sudah berkali-kali bilang "tunda sampai terbukti dibutuhkan" (ledger dua sisi, refresh token, modul pinjaman, SHU, dsb). Dikelompokkan jadi satu bagian terpisah di akhir dokumen ini, **bukan sebagai tugas Fase 3.2**, supaya tetap tercatat tanpa ikut menyeret prioritas sekarang.

Prinsip yang tetap dipegang, sama seperti fase-fase sebelumnya: **status_code 400** untuk seluruh error bisnis lewat `AppError` (konsisten dengan Fase 3), **router tidak pernah memanggil repository langsung**, **service yang memegang `commit`/`rollback`**, dan **tidak menambah kerumitan yang belum terbukti dibutuhkan**.

---

## 1. Prasyarat

- [ ] Fase 1 s/d Fase 3.1 sudah diimplementasikan dan test-nya hijau (RBAC, `MemberStatus` enum, row locking `withdraw`, `audit_logs`, `app/core/exceptions.py` berisi `AppError` dan turunannya untuk modul simpanan).
- [ ] Git bersih, kondisi Fase 3.1 sudah di-commit sebagai titik aman sebelum mulai bagian ini.
- [ ] Baca ulang Fase 3 bagian 3 ("Tidak termasuk — ditunda") dan bagian 12 sebelum mengerjakan bagian ini, supaya tidak menambah lagi hal yang sudah sengaja kita tunda.

## 2. Cakupan

### Termasuk (Fase 3.2)

- Perbaikan presisi `Decimal` yang bocor di `savings_repository.py`.
- Penyeragaman exception: `member_service.py` dan `auth_service.py` pindah dari `ValueError` ke `AppError`, ditambah *global exception handler* untuk `IntegrityError` dan `Exception` umum.
- Penutupan celah IDOR pada profil anggota dan riwayat transaksi simpanan.
- Pengeksposan `GET /members` (dengan paginasi & pencarian) dan `DELETE /members/{member_id}` yang servicenya sudah ada sejak Fase 2A tapi belum pernah didaftarkan sebagai route.
- Perbaikan lapisan repository yang masih `commit()` sendiri (pelanggaran *transaction boundary*).
- Modernisasi `datetime.utcnow()` → `datetime.now(timezone.utc)`.
- Modernisasi `class Config` gaya Pydantic v1 → `ConfigDict` (Pydantic v2).
- Pembersihan *dead code*: `models/admin.py` dan metode `get_balance` yang terduplikasi.

### Tidak termasuk — diabaikan di dokumen ini karena tumpang tindih

- Precision `Decimal` di skema & service (sudah Fase 3 Langkah 5).
- Row locking `deposit`/`withdraw` (sudah Fase 3 Langkah 6–7). Catatan: saran "deposit juga perlu `FOR UPDATE`" di evaluasi eksternal **tidak diikuti** — `deposit` tidak punya risiko saldo minus/dobel, locking di situ cuma ongkos tanpa manfaat (lihat Fase 3 bagian 4.3).
- Validasi kepemilikan saldo via `savings.view_own`/`savings.view_all` (sudah Fase 3 Langkah 4 & 9).
- Infrastruktur `__pycache__`, `requirements.txt`, Alembic, folder `tests/` (sudah established sejak Fase 1 dan Fase 2.1/3.1).

### Tidak termasuk — sengaja ditunda (lihat bagian 6)

Ledger dua sisi & reversal, refresh token/logout/rate limiting/2FA/dual-approval, modul Pinjaman, modul SHU, alur pengunduran diri anggota (`close_membership`), ekspor laporan & notifikasi.

### Catatan lingkungan: perintah verifikasi di PowerShell (Windows) vs bash

Seluruh perintah verifikasi (`grep`, `rm`) di checklist Langkah 3, 7, 8, dan 9 ditulis dalam gaya bash — karena itu gaya yang konsisten dipakai sejak Fase 1 (`alembic upgrade head`, `pip install`, dsb. memang sama di kedua OS). Tapi `grep` dan `rm` sendiri **bukan** perintah bawaan Windows PowerShell. Kalau proyekmu dikerjakan di PowerShell (`D:\UB>`, bukan Git Bash/WSL), pakai padanan berikut:

| Dipakai di dokumen ini (bash) | Padanan PowerShell |
| --- | --- |
| `grep -rn "pola" app/` | `Get-ChildItem -Recurse -Path app -Filter *.py \| Select-String "pola"` |
| `grep -rn "pola" app/ alembic/ tests/` | `Get-ChildItem -Recurse -Path app,alembic,tests -Filter *.py \| Select-String "pola"` |
| `grep -c "pola" file.py` | `(Select-String -Path file.py -Pattern "pola").Count` |
| `rm app/models/admin.py` | `Remove-Item app\models\admin.py` |

`Select-String` punya alias singkat `sls`, dan `Get-ChildItem` punya alias `gci`. Perintah lain di dokumen ini (`python -c "..."`, `alembic ...`, `docker compose ...`, `pip ...`) berjalan sama persis di PowerShell maupun bash, tidak perlu diterjemahkan.

---

## 3. Yang Perlu Dipelajari — Teknologi Tambahan

- **`Decimal.quantize()`**: membulatkan `Decimal` ke presisi tetap (2 digit desimal) tanpa melalui representasi biner `float` sama sekali — ini yang membuat `Decimal` benar-benar presisi, bukan cuma "terlihat presisi" di schema tapi sudah bocor duluan di repository.
- **`fastapi.exception_handler` berlapis**: `AppError` (bisnis, 400), `IntegrityError` (pelanggaran constraint database, 409), `Exception` umum (bug tak terduga, 500 + log, tanpa membocorkan detail SQL ke response publik). Ketiganya didaftarkan terpisah di `app/main.py`, masing-masing menangani kelas masalah yang berbeda.
- **Paginasi offset-based (`skip`/`limit`) + total count**: pola standar untuk listing yang bisa tumbuh besar — dibahas juga sebagai pengantar sebelum kelak (kalau memang terbukti perlu) beralih ke keyset/cursor pagination untuk tabel yang sangat besar. Untuk skala koperasi kecil, offset-based sudah lebih dari cukup.

---

## 4. Langkah Kerja — Temuan Valid & Perbaikan Detail

### Langkah 1 — Perbaiki presisi `Decimal` yang bocor di `savings_repository.py`

**Lokasi:** `app/repositories/savings_repository.py`, fungsi `get_balance`.

**Alasan harus diperbaiki:** Fase 3 Langkah 5 mengubah `app/schemas/savings.py` supaya `BalanceResponse.balance` bertipe `Decimal`. Tapi Pydantic tidak peduli dari mana nilai itu berasal — kalau `get_balance` di repository masih mengembalikan hasil `float(...)`, maka presisi **sudah hilang duluan** sebelum sempat dibungkus jadi `Decimal` di schema. Konversi `Decimal → float → Decimal` ini membuat tipe data di schema jadi dekorasi kosong: terlihat presisi di kontrak API, tapi angkanya sendiri sudah rusak sejak di lapisan database. Untuk aplikasi yang mencatat uang anggota koperasi, ini persis jenis bug yang baru ketahuan saat rekonsiliasi saldo sudah selisih, bukan saat testing biasa (karena selisihnya kecil dan acak, bukan error yang jelas).

> **Catatan soal Rupiah tidak mengenal "sen":** `Decimal` di sini **bukan** untuk menampilkan koma ke pengguna — Rupiah memang bilangan bulat dan tetap akan tampil bulat. `Decimal` dipakai semata supaya *perhitungannya* eksak, karena `float` tidak bisa merepresentasikan desimal basis-10 secara tepat (`0.1 + 0.2` bisa jadi `0.30000000000000004`) — masalah ini bisa muncul begitu ada pembagian/perkalian non-bulat, seperti nanti saat SHU dibagi proporsional ke tiap anggota atau bunga pinjaman dihitung per bulan. Kolom `Numeric(12, 2)` dan tipe `Decimal` dipertahankan (bukan diganti `Integer`) justru supaya kelak modul Pinjaman/SHU yang memang butuh pecahan tidak perlu migrasi ulang tipe kolom — nilainya sendiri tetap dipaksa bulat lewat validasi di schema (lihat catatan di bawah), bukan lewat tipe kolomnya.

**Kode lama (`app/repositories/savings_repository.py`, warisan Fase 1.5 — belum pernah diubah):**

```python
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.savings import SavingsRecord
from app.models.enums import SavingsType, TransactionType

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
    return float(deposits - withdrawals)   # <-- presisi hilang di sini
```

**Kode pengganti:**

```python
from decimal import Decimal
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.savings import SavingsRecord
from app.models.enums import SavingsType, TransactionType

ZERO = Decimal("0")

def get_balance(db: Session, member_id: int, savings_type: SavingsType) -> Decimal:
    deposits = db.query(func.coalesce(func.sum(SavingsRecord.amount), ZERO)).filter(
        SavingsRecord.member_id == member_id,
        SavingsRecord.savings_type == savings_type,
        SavingsRecord.transaction_type == TransactionType.DEPOSIT,
    ).scalar()
    withdrawals = db.query(func.coalesce(func.sum(SavingsRecord.amount), ZERO)).filter(
        SavingsRecord.member_id == member_id,
        SavingsRecord.savings_type == savings_type,
        SavingsRecord.transaction_type == TransactionType.WITHDRAWAL,
    ).scalar()
    balance = (deposits or ZERO) - (withdrawals or ZERO)
    return balance.quantize(Decimal("1"))
```

**Dua hal yang perlu dipahami, bukan cuma disalin:**

- Kolom `SavingsRecord.amount` sudah bertipe `Numeric(12, 2)` sejak Fase 1 — driver `psycopg2` memang **sudah** mengembalikan `Decimal` secara native untuk tipe ini, bukan `float`. Artinya satu-satunya sumber kerusakan presisi di fungsi ini adalah pemanggilan `float(...)` di baris terakhir — bukan di query SQL-nya. Menghapus `float(...)` saja sudah cukup; tidak perlu mengubah apa pun di sisi `SELECT`.
- `func.coalesce(..., ZERO)` dipakai supaya kalau belum ada transaksi sama sekali, hasilnya tetap `Decimal("0")`, bukan `0` (`int`) yang nanti bisa memicu `TypeError` saat dikurangkan dengan `Decimal` di baris berikutnya pada beberapa versi SQLAlchemy.
- `quantize(Decimal("1"))` membulatkan hasil akhir ke bilangan bulat terdekat (tanpa sisa desimal) — ini sekadar jaring pengaman di titik keluar fungsi, karena yang benar-benar mencegah angka pecahan masuk ke sistem adalah validasi di schema (lihat poin berikutnya), bukan pembulatan di titik ini.

**Validasi tambahan supaya nominal memang selalu bulat sejak masuk** (`app/schemas/savings.py`, melengkapi `SavingsRequest` dari Fase 3 Langkah 5):

```python
from decimal import Decimal
from pydantic import BaseModel, Field, field_validator

class SavingsRequest(BaseModel):
    member_id: int
    savings_type: SavingsType
    amount: Decimal = Field(gt=0)

    @field_validator("amount")
    @classmethod
    def amount_must_be_whole_rupiah(cls, value: Decimal) -> Decimal:
        if value != value.to_integral_value():
            raise ValueError("Nominal harus bilangan bulat (Rupiah tidak memiliki pecahan)")
        return value
```

Dengan validator ini, input seperti `50000.50` akan ditolak Pydantic dengan `422` **sebelum** sempat masuk ke service — konsisten dengan prinsip "validasi berlapis" yang sudah dipegang sejak Fase 3 bagian 4.1 (schema menjaga bentuk & tipe data, service menjaga aturan bisnis).

**Dampak lanjutan yang otomatis ikut benar setelah fix ini:** `savings_service.get_own_balance`, `get_member_balance`, dan router `/savings/balance/me` serta `/savings/balance/{member_id}` dari Fase 3 **tidak perlu diubah sama sekali** — mereka sudah menulis anotasi tipe `Decimal` dengan asumsi repository mengembalikan `Decimal` yang benar; sekarang asumsi itu baru benar-benar terpenuhi.

**Checklist verifikasi:**
- [ ] Jalankan satu `deposit` lalu satu `withdraw` dengan nominal bulat biasa (mis. deposit `100000`, withdraw `33333`), lalu cek `GET /savings/balance/me` — hasil harus persis `66667`, bilangan bulat tanpa sisa desimal.
- [ ] Kirim `amount: 50000.50` ke `POST /savings/deposit` → harus ditolak `422` oleh validator schema, tidak pernah sampai ke service.
- [ ] Tambah satu unit test baru: `tests/unit/test_savings_service.py` — assert `isinstance(balance, Decimal)` dan **bukan** `isinstance(balance, float)` sekaligus, karena `Decimal` dan `float` sama-sama lolos test "nilai sama" kalau dibandingkan dengan `==` secara ceroboh.

---

### Langkah 2 — Lengkapi *exception handler* terpusat (`IntegrityError` & `Exception` umum)

**Lokasi:** `app/main.py`.

**Alasan harus diperbaiki:** Fase 3 Langkah 10 sudah membangun `app/core/exceptions.py` dan mendaftarkan `@app.exception_handler(AppError)` — tapi itu cuma menangkap error bisnis yang memang sengaja kita lempar sendiri. Kalau terjadi pelanggaran *constraint* database (misalnya dua request mendaftar dengan `identity_number` yang sama persis bersamaan, lolos validasi di level Python tapi gagal di level `UNIQUE` constraint Postgres) atau ada bug tak terduga yang melempar exception apa pun di luar `AppError`, FastAPI akan mengembalikan **stack trace mentah** ke response — ini membocorkan struktur tabel, nama kolom, bahkan potongan query SQL ke siapa pun yang memanggil endpoint publik.

> **Kenapa handler-nya di `app/main.py`, bukan di `app/core/exceptions.py`:** ini pemisahan tanggung jawab yang sama dengan layering router/service/repository yang sudah kita pegang sejak Fase 1. `exceptions.py` cuma berisi **definisi** exception (`AppError` dan turunannya) — objek domain murni, tidak tahu apa-apa soal HTTP, `Request`, atau `JSONResponse`, sama kelasnya dengan file di `app/models/`. Sedangkan **pendaftaran handler** (`@app.exception_handler(...)`) adalah soal "begitu exception X muncul, ubah jadi response HTTP seperti apa" — ini butuh `app` (instance FastAPI) dan detail infrastruktur web, jadi tempatnya di `app/main.py` yang memang sudah berperan sebagai *composition root* sejak Fase 1 (tempat `app.include_router(...)` dirangkai). Kalau handler ikut ditaruh di `exceptions.py`, file itu jadi harus mengimpor FastAPI dan tidak lagi bisa dipakai di konteks non-HTTP (misalnya dipanggil dari `scripts/seed_superadmin.py`) tanpa menyeret seluruh FastAPI ikut ter-import. Kalau suatu saat jumlah handler bertambah banyak dan `main.py` terasa penuh, pisahkan jadi `app/core/error_handlers.py` (berisi fungsi-fungsi handler, boleh mengimpor FastAPI) lalu panggil `register_exception_handlers(app)` dari `main.py` — tapi untuk tiga handler sekarang ini belum perlu (KISS).

**Kode pengganti (tambahan di `app/main.py`, setelah handler `AppError` yang sudah ada dari Fase 3):**

```python
# app/main.py — tambahan
import logging
from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from app.core.exceptions import AppError

logger = logging.getLogger(__name__)

@app.exception_handler(AppError)
def handle_app_error(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

@app.exception_handler(IntegrityError)
def handle_integrity_error(request: Request, exc: IntegrityError):
    db_detail = str(getattr(exc, "orig", exc))
    logger.warning("Database integrity error pada %s: %s", request.url.path, db_detail)
    return JSONResponse(
        status_code=409,
        content={"detail": "Data konflik atau sudah terdaftar di sistem."},
    )

@app.exception_handler(Exception)
def handle_unhandled_exception(request: Request, exc: Exception):
    logger.error("Unhandled error pada %s: %s", request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Terjadi kesalahan internal pada server."},
    )
```

**Alur kode yang seharusnya:** request masuk → router memanggil service → service melempar `AppError` (ditangani 400/409 sesuai jenisnya) **atau** terjadi pelanggaran constraint Postgres yang baru ketahuan saat `db.commit()` (ditangkap sebagai `IntegrityError`, 409) **atau** bug tak terduga (`Exception` umum, 500, dicatat lengkap ke log server tapi response ke klien tetap pesan generik). Tidak ada satu pun jalur yang membuat detail internal (nama tabel, nama kolom, isi query) sampai ke response JSON yang dilihat pemanggil API.

> **Catatan urutan pendaftaran handler:** FastAPI mencocokkan *exception handler* dari yang paling spesifik ke paling umum, jadi urutan penulisan tiga dekorator di atas tidak memengaruhi perilaku — tapi tetap ditulis dari spesifik (`AppError`) ke umum (`Exception`) di kode supaya mudah dibaca orang lain.

**Checklist verifikasi:**
- [ ] Coba daftarkan dua anggota dengan `identity_number` sama lewat dua request nyaris bersamaan (atau simulasikan lewat test dengan `db.add` dua baris identik lalu `commit`) → harus dapat `409`, bukan `500` dengan stack trace Postgres.
- [ ] Simulasikan bug sembarang (misalnya `raise RuntimeError("test")` sementara di satu endpoint) → pastikan response tetap `{"detail": "Terjadi kesalahan internal pada server."}` dengan status `500`, dan detail errornya justru muncul lengkap di log server (bukan di response).

---

### Langkah 3 — Seragamkan exception: `member_service.py` & `auth_service.py` dari `ValueError` ke `AppError`

**Lokasi:** `app/services/member_service.py`, `app/services/auth_service.py`, dan router terkait (`app/routers/members.py`, `app/routers/auth.py`).

**Alasan harus diperbaiki:** Sejak Fase 1 sampai Fase 2A, `member_service.py` dan `auth_service.py` melempar `ValueError` polos, lalu setiap router membungkusnya manual dengan `try/except ValueError: raise HTTPException(400, ...)`. Fase 3 memperkenalkan `AppError` tapi **hanya** dipakai di `savings_service.py` — `member_service.py` dan `auth_service.py` tidak ikut dimigrasikan. Akibatnya sekarang ada dua gaya penanganan error yang hidup berdampingan dalam satu basis kode: kalau suatu saat ada developer baru (atau kamu sendiri beberapa bulan lagi) menambah endpoint baru di `members.py` dan lupa membungkus `try/except ValueError`, aplikasi akan mengembalikan `500 Internal Server Error` untuk kasus yang sebetulnya cuma kesalahan input biasa (misalnya "NIK sudah terdaftar") — padahal dengan `AppError` + handler terpusat dari Langkah 2, kasus seperti itu otomatis tertangani tanpa router perlu tahu apa-apa.

**Tambahan di `app/core/exceptions.py` (melengkapi yang sudah ada dari Fase 3):**

```python
# app/core/exceptions.py — tambahan subclass untuk member & auth
class DuplicateIdentityNumberError(AppError):
    pass

class DuplicateUsernameError(AppError):
    pass

class MemberNotFoundError(AppError):
    pass

class MemberAlreadyProcessedError(AppError):
    pass

class InvalidCredentialsError(AppError):
    pass
```

**Kode lama (`app/services/member_service.py`, Fase 2A):**

```python
def register_member(db: Session, data: MemberCreate) -> Member:
    if member_repository.get_by_identity_number(db, data.identity_number):
        raise ValueError("Nomor identitas sudah terdaftar")
    username = getattr(data, "username", None) or data.identity_number
    if db.query(User).filter(User.username == username).first():
        raise ValueError("Username sudah terdaftar")
    # ...

def approve_member(db: Session, member_id: int, actor_user_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if not member:
        raise ValueError("Anggota tidak ditemukan")
    if member.status != MemberStatus.PENDING:
        raise ValueError("Anggota ini sudah diproses sebelumnya")
    # ...
```

**Kode pengganti (`app/services/member_service.py`):**

```python
from app.core.exceptions import (
    DuplicateIdentityNumberError,
    DuplicateUsernameError,
    MemberNotFoundError,
    MemberAlreadyProcessedError,
)

def register_member(db: Session, data: MemberCreate) -> Member:
    if member_repository.get_by_identity_number(db, data.identity_number):
        raise DuplicateIdentityNumberError("Nomor identitas sudah terdaftar")
    username = getattr(data, "username", None) or data.identity_number
    if db.query(User).filter(User.username == username).first():
        raise DuplicateUsernameError("Username sudah terdaftar")
    # ... sisanya tidak berubah

def approve_member(db: Session, member_id: int, actor_user_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if not member:
        raise MemberNotFoundError("Anggota tidak ditemukan")
    if member.status != MemberStatus.PENDING:
        raise MemberAlreadyProcessedError("Anggota ini sudah diproses sebelumnya")
    # ... sisanya tidak berubah
```

Terapkan pola yang sama persis di `reject_member` dan `soft_delete_member` (`MemberNotFoundError`, `MemberAlreadyProcessedError`).

**Kode lama (`app/services/auth_service.py`, Fase 2A):**

```python
def authenticate_user(db: Session, username: str, password: str) -> User:
    user = user_repository.get_by_username(db, username)
    if not user or not verify_password(password, user.hashed_password):
        raise ValueError("Username atau password salah")
    return user
```

**Kode pengganti:**

```python
from app.core.exceptions import InvalidCredentialsError

def authenticate_user(db: Session, username: str, password: str) -> User:
    user = user_repository.get_by_username(db, username)
    if not user or not verify_password(password, user.hashed_password):
        raise InvalidCredentialsError("Username atau password salah")
    return user
```

> **Catatan keamanan — tidak berubah dari Fase 2A:** pesan error tetap disamakan untuk username tidak ada maupun password salah, supaya tidak membocorkan informasi *user enumeration*. `InvalidCredentialsError` cuma mengganti jenis exception-nya, bukan isi pesannya.

**Rapikan router — hapus `try/except ValueError` manual, karena sekarang ditangkap otomatis oleh handler `AppError` dari Langkah 2:**

**Kode lama (`app/routers/members.py`):**

```python
@router.post("/register", response_model=MemberOut)
def register(data: MemberCreate, db: Session = Depends(get_db)):
    try:
        return member_service.register_member(db, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{member_id}/approve", response_model=MemberOut)
def approve(member_id: int, db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.approve"))):
    try:
        return member_service.approve_member(db, member_id, actor_user_id=user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
```

**Kode pengganti:**

```python
@router.post("/register", response_model=MemberOut)
def register(data: MemberCreate, db: Session = Depends(get_db)):
    return member_service.register_member(db, data)

@router.post("/{member_id}/approve", response_model=MemberOut)
def approve(member_id: int, db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.approve"))):
    return member_service.approve_member(db, member_id, actor_user_id=user_id)
```

Terapkan pola pembersihan yang sama di `reject`, dan di `app/routers/auth.py` untuk endpoint `/login`.

**Alur kode yang seharusnya:** router sekarang benar-benar cuma "pelayan" — terima request, teruskan ke service, kembalikan hasil. Tidak ada satu baris pun `try/except` di router mana pun di seluruh aplikasi (member, auth, savings — ketiganya sekarang konsisten). Semua keputusan "ini error apa, status code berapa" hidup di satu tempat: kelas-kelas turunan `AppError` di `app/core/exceptions.py`, dan satu handler terpusat di `app/main.py` dari Langkah 2.

**Checklist verifikasi:**
- [ ] Semua test Fase 2.1 yang lama (login gagal, approve ganda, reject ganda, dsb.) tetap hijau — hanya jenis exception-nya yang berubah, pesan dan status code (`401` untuk login, `400` untuk approve/reject) harus tetap sama persis seperti sebelumnya.
- [ ] Grep seluruh codebase untuk `except ValueError` di folder `routers/` — hasilnya harus nol.

---

### Langkah 4 — Tutup celah IDOR pada profil anggota & riwayat simpanan

**Lokasi:** `app/routers/members.py` (endpoint detail anggota belum ada sama sekali), `app/routers/savings.py` (endpoint riwayat belum ada sama sekali — Fase 3 cuma membangun service `get_history`, belum pernah didaftarkan sebagai route).

**Alasan harus diperbaiki:** Fase 3 Langkah 9 sudah menutup celah ini **khusus untuk saldo** (`/savings/balance/me` vs `/savings/balance/{member_id}`, masing-masing dengan permission `savings.view_own`/`savings.view_all`). Tapi fungsi `get_history` yang dibangun di langkah yang sama **belum pernah disambungkan ke router sama sekali** — artinya sampai saat ini tidak ada cara mengakses riwayat transaksi lewat API, dan begitu endpoint itu dibuat asal-asalan (misalnya `GET /savings/history/{member_id}` tanpa pengecekan kepemilikan), siapa pun yang tahu/menebak `member_id` anggota lain bisa melihat seluruh riwayat setor-tarik orang itu. Hal yang sama berlaku untuk profil anggota: `GET /members/{member_id}` juga belum pernah dirancang di dokumen manapun — kalau dibuat tanpa pengecekan kepemilikan, NIK dan data pribadi anggota lain bisa bocor lewat endpoint yang terlihat tidak berbahaya.

**Permission baru yang dibutuhkan** (lanjutkan pola `bulk_insert` yang sama seperti Fase 2A Langkah 2 dan Fase 3 Langkah 2 — permission transaksi sudah memakai id 4–7, jadi permission anggota ini memakai id 8–9; **cek dulu isi tabel `permissions` di database aktual** sebelum menjalankan migration ini supaya id tidak bentrok):

```python
# alembic/versions/xxxx_add_member_management_permissions.py
import sqlalchemy as sa
from alembic import op

def upgrade():
    permissions_table = sa.table(
        "permissions", sa.column("id", sa.Integer), sa.column("code", sa.String), sa.column("name", sa.String)
    )
    op.bulk_insert(permissions_table, [
        {"id": 8, "code": "members.view_all", "name": "Melihat profil dan daftar semua anggota"},
        {"id": 9, "code": "members.delete", "name": "Menghapus (soft delete) data anggota"},
    ])
    role_permissions_table = sa.table(
        "role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer)
    )
    op.bulk_insert(role_permissions_table, [
        {"role_id": 1, "permission_id": 8},  # SUPERADMIN
        {"role_id": 1, "permission_id": 9},
    ])

def downgrade():
    op.execute("DELETE FROM role_permissions WHERE permission_id IN (8, 9)")
    op.execute("DELETE FROM permissions WHERE id IN (8, 9)")
```

**Service tambahan (`app/services/member_service.py`):**

```python
from app.core.exceptions import MemberNotFoundError

def get_own_profile(db: Session, actor_user_id: int) -> Member:
    member = member_repository.get_by_user_id(db, actor_user_id)
    if member is None:
        raise MemberNotFoundError("Profil anggota tidak ditemukan untuk akun ini")
    return member

def get_member_profile(db: Session, member_id: int) -> Member:
    # dipakai petugas lewat permission members.view_all
    member = member_repository.get_by_id(db, member_id)
    if member is None or member.deleted_at is not None:
        raise MemberNotFoundError("Anggota tidak ditemukan")
    return member
```

**Router tambahan (`app/routers/members.py`):**

```python
from app.core.security import require_permission
from app.services import member_service

@router.get("/me", response_model=MemberOut)
def my_profile(db: Session = Depends(get_db), actor_id: int = Depends(get_current_user_id)):
    return member_service.get_own_profile(db, actor_id)

@router.get("/{member_id}", response_model=MemberOut)
def get_member(
    member_id: int,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("members.view_all")),
):
    return member_service.get_member_profile(db, member_id)
```

**`get_current_user_id` belum pernah ada di fase manapun — ini harus benar-benar dibuat, bukan diasumsikan sudah ada.** Alasannya: endpoint `/members/me` sengaja **tidak** memakai `require_permission(code)` — siapa pun yang sudah login (anggota biasa sekalipun) berhak melihat profilnya sendiri, tidak perlu permission granular untuk itu. Tapi `require_permission` dari Fase 2A ditulis sebagai **satu fungsi yang membungkus dua hal sekaligus**: dekode token *dan* cek permission jadi satu — tidak ada versi "cuma dekode token saja" yang bisa dipakai ulang. Perlu diekstrak dulu.

**Kode lama (`app/core/security.py`, Fase 2A — dekode token tercampur dengan cek permission):**

```python
def require_permission(code: str):
    def dependency(
        credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
        db: Session = Depends(get_db),
    ) -> int:
        try:
            payload = jwt.decode(credentials.credentials, settings.secret_key, algorithms=["HS256"])
            user_id = int(payload.get("sub"))
        except (JWTError, TypeError, ValueError):
            raise HTTPException(status_code=401, detail="Token tidak valid")

        has_permission = (
            db.query(User)
            .join(user_roles, User.id == user_roles.c.user_id)
            .join(role_permissions, user_roles.c.role_id == role_permissions.c.role_id)
            .join(Permission, role_permissions.c.permission_id == Permission.id)
            .filter(User.id == user_id, Permission.code == code)
            .first()
        )
        if not has_permission:
            raise HTTPException(status_code=403, detail="Tidak punya izin untuk aksi ini")
        return user_id
    return dependency
```

**Kode pengganti — `get_current_user_id` diekstrak jadi dependency sendiri, `require_permission` memakainya ulang (DRY, bukan menyalin ulang logic dekode token):**

```python
# app/core/security.py — tambahan get_current_user_id, require_permission diubah memakainya

def get_current_user_id(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> int:
    try:
        payload = jwt.decode(credentials.credentials, settings.secret_key, algorithms=["HS256"])
        return int(payload.get("sub"))
    except (JWTError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Token tidak valid")


def require_permission(code: str):
    def dependency(
        user_id: int = Depends(get_current_user_id),
        db: Session = Depends(get_db),
    ) -> int:
        has_permission = (
            db.query(User)
            .join(user_roles, User.id == user_roles.c.user_id)
            .join(role_permissions, user_roles.c.role_id == role_permissions.c.role_id)
            .join(Permission, role_permissions.c.permission_id == Permission.id)
            .filter(User.id == user_id, Permission.code == code)
            .first()
        )
        if not has_permission:
            raise HTTPException(status_code=403, detail="Tidak punya izin untuk aksi ini")
        return user_id
    return dependency
```

Perhatikan: `require_permission` sekarang **lebih pendek**, bukan lebih panjang — logic dekode token (`jwt.decode`, tangkap `JWTError`, raise `401`) cuma ditulis sekali di `get_current_user_id`, lalu dipakai ulang lewat `Depends(get_current_user_id)`. Ini bukan menambah lapisan baru yang rumit, tapi justru menghapus duplikasi yang sebelumnya tersembunyi di dalam `require_permission`.

**Checklist verifikasi tambahan untuk fungsi ini:**
- [ ] Semua endpoint yang sebelumnya memakai `require_permission(code)` (members approve/reject/pending, savings deposit/withdraw/balance) tetap berperilaku sama persis — `401` untuk token tidak valid, `403` untuk permission kurang. Ini murni refactor internal, bukan perubahan kontrak API.
- [ ] `GET /members/me` dengan token valid tapi tanpa permission apa pun (anggota biasa) → tetap `200`, membuktikan `get_current_user_id` benar-benar tidak mengecek permission.
- [ ] `GET /members/me` tanpa token / token rusak → `401`, sama seperti endpoint yang dilindungi `require_permission`.

**Router tambahan untuk riwayat simpanan (`app/routers/savings.py`, melengkapi yang sudah ada dari Fase 3 Langkah 9):**

```python
from app.schemas.savings import SavingsHistoryItem  # baru, lihat di bawah

@router.get("/history/me", response_model=list[SavingsHistoryItem])
def my_history(
    savings_type: SavingsType | None = None,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.view_own")),
):
    member = member_repository.get_by_user_id(db, actor_id)
    if member is None:
        raise MemberNotActiveError("Anggota tidak ditemukan untuk akun ini")
    return savings_service.get_history(db, member.id, savings_type, limit, offset)

@router.get("/history/{member_id}", response_model=list[SavingsHistoryItem])
def member_history(
    member_id: int,
    savings_type: SavingsType | None = None,
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.view_all")),
):
    return savings_service.get_history(db, member_id, savings_type, limit, offset)
```

```python
# app/schemas/savings.py — tambahan
from datetime import datetime

class SavingsHistoryItem(BaseModel):
    id: int
    savings_type: SavingsType
    transaction_type: TransactionType
    amount: Decimal
    created_at: datetime

    class Config:
        from_attributes = True
```

**Alur kode yang seharusnya, persis mengikuti pola `/savings/balance/me` vs `/savings/balance/{member_id}` yang sudah terbukti aman di Fase 3:** identitas pemanggil **selalu** diambil dari token (lewat `require_permission` atau `get_current_user_id`), **tidak pernah** dari `member_id` yang dikirim bebas di path/body ketika yang diakses adalah data sendiri. Endpoint `/me` dan `/{member_id}` sengaja dipisah sebagai dua route berbeda (bukan satu route dengan parameter opsional) persis dengan alasan yang sama seperti di Fase 3: supaya permission yang dicek benar-benar `*.view_own` untuk data sendiri dan `*.view_all` untuk data anggota lain, tidak bisa tertukar lewat satu parameter yang sama.

**Checklist verifikasi:**
- [ ] Anggota A login, panggil `/members/me` dan `/savings/history/me` → berhasil, isinya data miliknya sendiri.
- [ ] Anggota A (tanpa permission `members.view_all`/`savings.view_all`) coba panggil `/members/{id milik anggota B}` dan `/savings/history/{id milik anggota B}` → harus `403`, bukan `200` dengan data anggota B.
- [ ] Petugas dengan `members.view_all` dan `savings.view_all` → bisa mengakses data anggota mana pun lewat endpoint `{member_id}`.

---

### Langkah 5 — Ekspos `GET /members` (paginasi & pencarian) dan `DELETE /members/{member_id}`

**Lokasi:** `app/repositories/member_repository.py`, `app/services/member_service.py`, `app/routers/members.py`.

**Alasan harus diperbaiki:** `soft_delete_member` sudah dibangun lengkap sejak Fase 2A Langkah 8 (termasuk audit log-nya), tapi **tidak pernah didaftarkan sebagai route** — artinya sampai sekarang satu-satunya cara "menghapus" anggota adalah manual lewat database, yang melewati seluruh lapisan validasi dan audit log yang sudah susah payah kita bangun. Begitu juga listing anggota: admin/petugas koperasi sampai saat ini tidak punya cara melihat daftar seluruh anggota lewat API sama sekali (hanya `GET /members/pending` yang ada). Kalau jumlah anggota koperasi sudah ratusan, query listing tanpa paginasi juga akan jadi masalah performa — jadi sekalian dirancang dengan paginasi dari awal, bukan ditambal belakangan.

**Repository tambahan (`app/repositories/member_repository.py`):**

```python
def list_members(
    db: Session, skip: int = 0, limit: int = 20, search: str | None = None
) -> tuple[list[Member], int]:
    query = db.query(Member).filter(Member.deleted_at.is_(None))
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            (Member.full_name.ilike(pattern)) | (Member.member_number.ilike(pattern))
        )
    total = query.count()
    items = query.order_by(Member.created_at.desc()).offset(skip).limit(limit).all()
    return items, total
```

**Service tambahan (`app/services/member_service.py`) — tipis, cuma meneruskan, konsisten dengan prinsip "router tidak pernah memanggil repository langsung" yang sudah dipegang sejak Fase 1:**

```python
def list_members(db: Session, skip: int, limit: int, search: str | None) -> tuple[list[Member], int]:
    return member_repository.list_members(db, skip, limit, search)
```

**Schema tambahan (`app/schemas/member.py`):**

```python
class MemberListResponse(BaseModel):
    items: list[MemberOut]
    total: int
    skip: int
    limit: int
```

**Router tambahan (`app/routers/members.py`):**

```python
@router.get("", response_model=MemberListResponse)
def list_members(
    skip: int = 0,
    limit: int = 20,
    search: str | None = None,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("members.view_all")),
):
    items, total = member_service.list_members(db, skip, limit, search)
    return MemberListResponse(items=items, total=total, skip=skip, limit=limit)

@router.delete("/{member_id}", status_code=204)
def delete_member(
    member_id: int,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("members.delete")),
):
    member_service.soft_delete_member(db, member_id, actor_user_id=actor_id)
```

**Alur kode yang seharusnya:** `GET /members` dan `DELETE /members/{id}` sama-sama lewat `require_permission`, sama-sama meneruskan ke fungsi service yang **sudah ada**, sama-sama tidak membungkus `try/except` manual (error dari `soft_delete_member` — kalau diubah ke `AppError` sesuai Langkah 3 — otomatis ditangani handler terpusat). Tidak ada logic baru yang ditulis di service selain `list_members` (yang memang belum ada); `soft_delete_member` dipakai apa adanya dari Fase 2A, cuma sekarang benar-benar bisa dipanggil lewat API.

**Checklist verifikasi:**
- [ ] `GET /members?limit=5&skip=0` dengan >5 anggota di database → hasil `items` cuma 5, `total` menunjukkan jumlah sebenarnya.
- [ ] `GET /members?search=Budi` → hanya anggota dengan nama/nomor anggota mengandung "Budi" yang muncul.
- [ ] `DELETE /members/{id}` oleh user tanpa `members.delete` → `403`. Oleh user dengan permission itu → `204`, dan anggota tersebut tidak lagi muncul di `GET /members` maupun `GET /members/pending`.
- [ ] Audit log `SOFT_DELETE` tercatat dengan `actor_user_id` yang benar (ini sudah diuji di Fase 2.1 untuk pemanggilan langsung ke service — sekarang tinggal pastikan jalur dari endpoint HTTP juga menghasilkan `actor_user_id` yang sama, bukan `None`).

---

### Langkah 6 — Perbaiki lapisan repository yang `commit()` sendiri

**Lokasi:** `app/repositories/member_repository.py`, fungsi `create`.

**Alasan harus diperbaiki:** Sejak Fase 1, `member_repository.create()` melakukan `db.commit()` sendiri. Ini sudah tidak konsisten sejak Fase 2A memperkenalkan prinsip "audit log dan perubahan data harus satu transaksi atomik, cuma service yang boleh `commit`" (ditegaskan eksplisit lewat `audit_log_repository.create()` yang **sengaja tidak** `commit()` sendiri). Saat ini belum ada bug aktif karena `member_repository.create()` kebetulan selalu jadi langkah terakhir sebelum `return` di `register_member` — tapi begitu suatu saat kamu menambah langkah lain **setelah** pemanggilan `create()` (misalnya mengirim notifikasi, atau mencatat audit log pendaftaran), commit yang sudah terjadi duluan di repository membuat baris anggota itu **tidak bisa ikut di-rollback** kalau langkah sesudahnya gagal — persis skenario *partial commit* yang sudah kita hindari mati-matian di `approve_member`/`reject_member`.

**Kode lama (`app/repositories/member_repository.py`, warisan Fase 1):**

```python
def create(db: Session, member: Member) -> Member:
    db.add(member)
    db.commit()
    db.refresh(member)
    return member
```

**Kode pengganti:**

```python
def create(db: Session, member: Member) -> Member:
    db.add(member)
    db.flush()
    return member
```

**Penyesuaian wajib di pemanggil (`app/services/member_service.py`, fungsi `register_member`):** karena `create()` sekarang tidak lagi `commit()`/`refresh()` sendiri, service yang memanggilnya **wajib** melakukan `commit()` + `refresh()` di akhir, persis pola yang sudah dipakai di `approve_member`/`reject_member` sejak Fase 2A:

```python
def register_member(db: Session, data: MemberCreate) -> Member:
    if member_repository.get_by_identity_number(db, data.identity_number):
        raise DuplicateIdentityNumberError("Nomor identitas sudah terdaftar")
    username = getattr(data, "username", None) or data.identity_number
    if db.query(User).filter(User.username == username).first():
        raise DuplicateUsernameError("Username sudah terdaftar")

    try:
        user = User(username=username, hashed_password=hash_password(data.password))
        db.add(user)
        db.flush()

        role_anggota = db.query(Role).filter(Role.code == "ANGGOTA").first()
        if role_anggota is not None:
            db.execute(user_roles.insert().values(user_id=user.id, role_id=role_anggota.id))

        member = Member(
            user_id=user.id,
            full_name=data.full_name,
            identity_number=data.identity_number,
            status=MemberStatus.PENDING,
        )
        member = member_repository.create(db, member)

        db.commit()
        db.refresh(member)
        return member
    except Exception:
        db.rollback()
        raise
```

**Alur kode yang seharusnya:** satu transaksi (`User` → role `ANGGOTA` → `Member`) → `db.flush()` di tiap langkah untuk memperoleh `id` yang dibutuhkan langkah berikutnya → **satu** `db.commit()` di paling akhir → `rollback()` kalau ada exception di tengah jalan. Ini pola yang sama persis dengan `approve_member`/`reject_member`/`deposit`/`withdraw` — sekarang benar-benar konsisten di semua service, tidak ada lagi repository yang diam-diam melakukan commit sendiri di tempat lain.

**Checklist verifikasi:**
- [ ] Jalankan ulang seluruh test registrasi anggota dari Fase 2.1 (`tests/integration/test_member_registration.py`) — harus tetap hijau tanpa perubahan assertion.
- [ ] Tambahkan satu test baru yang memaksa langkah role assignment gagal (`monkeypatch` pada `db.execute` untuk `user_roles.insert()`) → pastikan **baris `User` ikut hilang** setelah rollback (sebelum fix ini, ada risiko `User` sudah ter-commit sendirian tanpa `Member` kalau skenarionya dibalik; sesudah fix, satu kegagalan membatalkan semuanya).

---

### Langkah 7 — `datetime.utcnow()` → `datetime.now(timezone.utc)`

**Lokasi:** `app/core/security.py` (klaim `exp` JWT), `app/services/member_service.py` (`generate_member_number`, timestamp approve/reject bila ada).

**Alasan harus diperbaiki:** `datetime.utcnow()` menghasilkan *naive datetime* (tanpa info zona waktu) dan **deprecated sejak Python 3.12** — akan dihapus total di versi Python mendatang. Mencampur *naive* dan *aware* datetime dalam satu basis kode sering memicu `TypeError: can't compare offset-naive and offset-aware datetimes` yang baru muncul di produksi, bukan saat development (karena biasanya semua datetime di development kebetulan konsisten naive, sampai ada satu library pihak ketiga yang mengembalikan aware datetime). Catatan penting: **seluruh dokumen roadmap Fase 1 s/d 3** juga masih menulis `datetime.utcnow()` — jadi perbaikan ini bukan cuma soal kode, tapi juga perlu disadari sebagai utang yang terbawa dari semua fase sebelumnya.

**Kode lama (`app/core/security.py`):**

```python
from datetime import datetime, timedelta

def create_access_token(subject: str) -> str:
    expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub": subject, "exp": expire}, settings.secret_key, algorithm="HS256")
```

**Kode pengganti:**

```python
from datetime import datetime, timedelta, timezone

def create_access_token(subject: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub": subject, "exp": expire}, settings.secret_key, algorithm="HS256")
```

**Kode lama (`app/services/member_service.py`, `generate_member_number`):**

```python
from datetime import datetime

def generate_member_number(db: Session) -> str:
    year = datetime.utcnow().year
    # ...
```

**Kode pengganti:**

```python
from datetime import datetime, timezone

def generate_member_number(db: Session) -> str:
    year = datetime.now(timezone.utc).year
    # ...
```

**Checklist verifikasi:**
- [ ] `grep -rn "datetime.utcnow" app/` → hasilnya nol di seluruh folder `app/`.
- [ ] Login, pastikan token tetap kedaluwarsa sesuai `access_token_expire_minutes` (perilaku fungsional tidak berubah, cuma representasi internalnya yang kini *timezone-aware*).
- [ ] Jalankan ulang test concurrency nomor anggota dari Fase 2.1 — format `UB{tahun}-{nomor:03d}` harus tetap sama persis.

---

### Langkah 8 — Modernisasi `class Config` Pydantic v1 → `ConfigDict` (Pydantic v2)

**Lokasi:** `app/schemas/member.py` (`MemberOut`), `app/schemas/savings.py` (`SavingsHistoryItem` dari Langkah 4), dan skema lain yang masih memakai `class Config: from_attributes = True`.

**Alasan harus diperbaiki:** Proyek ini sejak awal memakai `pydantic-settings` dan gaya penulisan yang konsisten dengan Pydantic v2. Kalau ada skema yang `class Config`-nya tertulis dengan indentasi salah (sejajar di luar badan kelas, bukan di dalamnya), Python tidak akan melempar error sintaks — kelas `Config` itu cuma jadi kelas kosong yang tidak pernah dibaca oleh Pydantic, dan `from_attributes` diam-diam tidak aktif. Akibatnya, response model yang seharusnya otomatis mengonversi object SQLAlchemy (`Member`, `SavingsRecord`) ke JSON akan gagal dengan error validasi yang membingungkan ("value is not a valid dict") padahal kodenya "terlihat benar" sekilas. `ConfigDict` menghindari seluruh kelas masalah ini karena ditulis sebagai *class attribute* biasa, bukan nested class yang rawan salah indentasi.

**Kode lama (`app/schemas/member.py`):**

```python
class MemberOut(BaseModel):
    id: int
    member_number: str | None
    full_name: str
    status: str

    class Config:
        from_attributes = True
```

**Kode pengganti:**

```python
from pydantic import BaseModel, ConfigDict

class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    member_number: str | None
    full_name: str
    status: str
```

Terapkan pola yang sama di setiap skema respons lain yang membungkus object SQLAlchemy langsung (termasuk `SavingsHistoryItem` yang baru dibuat di Langkah 4 — ganti `class Config: from_attributes = True` di sana juga menjadi `model_config = ConfigDict(from_attributes=True)`).

**Checklist verifikasi:**
- [ ] `grep -rn "class Config" app/schemas/` → hasilnya nol.
- [ ] Jalankan ulang seluruh test API (`tests/api/`) — khususnya yang mengembalikan `MemberOut`/`BalanceResponse` — harus tetap hijau; kalau ada yang sebelumnya diam-diam gagal karena `from_attributes` tidak aktif, sekarang justru akan ketahuan dan harus diperbaiki.

---

### Langkah 9 — Bersihkan *dead code*: `models/admin.py` & duplikasi `get_balance`

**Lokasi:** `app/models/admin.py`, `app/services/savings_service.py`.

**Alasan harus diperbaiki:** `app/models/admin.py` sudah eksplisit diniatkan pensiun sejak Fase 2A (lihat diagram folder Langkah 6 pada dokumen Fase 2A: `admin.py # ❌ pensiun setelah migrasi data Langkah 3 selesai`), tapi daftar file yang "resmi dihapus" di teks Langkah 3 cuma menyebut `admin_repository.py`, `admin_service.py`, `routers/admin.py`, dan `scripts/create_admin.py` — modelnya sendiri kelewat tidak disebut secara eksplisit untuk dihapus, jadi berpotensi masih tertinggal di repo. File ini sudah tidak punya relasi aktif ke mana pun (tabel `admins` sendiri sudah di-`drop_table` lewat migration Fase 2A Langkah 3) — kalau tetap dibiarkan, developer baru bisa bingung mengira `Admin` masih dipakai, atau lebih buruk, mengimpornya lagi di kode baru padahal tabelnya sudah tidak ada.

Duplikasi `get_balance` di `savings_service.py` (dua definisi dengan nama sama dalam satu modul) adalah bug murni: Python memakai definisi yang paling akhir, definisi pertama **diam-diam tidak pernah jalan** tanpa ada pesan error apa pun — persis jenis bug yang sudah pernah diperingatkan di Fase 2A soal risiko dua `def upgrade()` di file migration Alembic (lihat catatan "jebakan umum" di Fase 2A Langkah 2), ternyata polanya terulang lagi di tempat lain.

**Saran perbaikan:**

```bash
# Hapus file model yang sudah tidak punya tabel maupun relasi aktif
rm app/models/admin.py

# Pastikan tidak ada import tersisa ke app.models.admin di seluruh proyek
grep -rn "models.admin" app/ alembic/ tests/
grep -rn "from app.models.admin import" app/ alembic/ tests/
```

Untuk duplikasi `get_balance` di `app/services/savings_service.py`: buka file tersebut, cari kedua definisi `def get_balance(...)`, bandingkan parameter dan isi keduanya satu per satu, lalu **pertahankan hanya satu** — kemungkinan besar pertahankan versi yang konsisten dengan `get_own_balance`/`get_member_balance` dari Fase 3 Langkah 9 (yang memanggil `savings_repository.get_balance` apa adanya tanpa logic tambahan), dan hapus definisi yang satunya.

**Checklist verifikasi:**
- [ ] `python -c "import app.main"` tidak error setelah `models/admin.py` dihapus (memastikan tidak ada import yang patah).
- [ ] `grep -c "def get_balance" app/services/savings_service.py` → hasilnya `1`.
- [ ] Jalankan ulang seluruh test suite (Fase 2.1 + 3.1) → tidak ada regresi.

---

## 5. Checklist Checkpoint Fase 3.2

* [ ] **CP-3.2.1:** Perbaiki `get_balance` di `savings_repository.py` supaya mengembalikan `Decimal`, bukan `float`.
* [ ] **CP-3.2.2:** Tambahkan *exception handler* terpusat untuk `IntegrityError` (409) dan `Exception` umum (500) di `app/main.py`.
* [ ] **CP-3.2.3:** Migrasikan `member_service.py` dan `auth_service.py` dari `ValueError` ke subclass `AppError`, bersihkan `try/except` manual di `routers/members.py` dan `routers/auth.py`.
* [ ] **CP-3.2.4:** Ekstrak `get_current_user_id` dari `require_permission` di `app/core/security.py`. Tambah permission `members.view_all` dan `members.delete` lewat migration, bangun endpoint `GET /members/me`, `GET /members/{member_id}`, `GET /savings/history/me`, `GET /savings/history/{member_id}` dengan validasi kepemilikan yang benar.
* [ ] **CP-3.2.5:** Ekspos `GET /members` (paginasi + pencarian) dan `DELETE /members/{member_id}` memakai service yang sudah ada sejak Fase 2A.
* [ ] **CP-3.2.6:** Ubah `member_repository.create()` dari `commit()` jadi `flush()`; sesuaikan `register_member` supaya `commit()` dipegang service.
* [ ] **CP-3.2.7:** Ganti seluruh `datetime.utcnow()` menjadi `datetime.now(timezone.utc)` di `app/core/security.py` dan `app/services/member_service.py`.
* [ ] **CP-3.2.8:** Migrasikan `class Config` ke `ConfigDict` di seluruh skema Pydantic yang membungkus object SQLAlchemy.
* [ ] **CP-3.2.9:** Hapus `app/models/admin.py` dan definisi `get_balance` yang terduplikasi di `savings_service.py`.

Kerjakan berurutan sesuai nomor di atas, jalankan test yang relevan setelah tiap langkah, commit kecil per langkah — bukan satu commit raksasa di akhir.

---

## 6. Kelompok Pekerjaan yang Sengaja Ditunda (YAGNI) — Catatan, Bukan Tugas Fase 3.2

Dikumpulkan jadi satu kelompok di sini supaya tetap tercatat dan tidak hilang dari radar, **tapi secara sadar tidak dikerjakan sekarang** — konsisten dengan preseden yang sudah berkali-kali kita pegang sejak Fase 1.5 (RBAC ditunda ke Fase 2A), Fase 2A (dual-approval/refresh token/2FA ditunda ke Fase Advanced), dan Fase 3 (ledger dua sisi, advisory lock, tabel `savings_accounts` ditunda sampai terbukti dibutuhkan).

| Pekerjaan | Kenapa ditunda | Sudah pernah dicatat di mana |
| --- | --- | --- |
| **Ledger dua sisi (`journal_entries`/`journal_lines`) & mekanisme *void*/reversal formal** | `savings_records` sejak Fase 1 memang sudah berbentuk append-only ledger sederhana yang cukup untuk kebutuhan sekarang; akuntansi berpasangan penuh adalah pekerjaan besar yang butuh desain Chart of Account, bukan tambalan kecil | Fase 3 bagian 3 ("Tidak termasuk") & bagian 12 |
| **Refresh token, logout/revocation, rate limiting, 2FA, dual-approval** | Butuh desain sesi (tabel `user_sessions` atau blacklist token) yang belum pernah dirancang; untuk skala satu koperasi kecil di tahap belajar, risiko token 30 menit tanpa revocation masih bisa diterima | Fase 2A bagian 8 ("Belum dibahas di sini, sengaja ditunda ke Fase Advanced") |
| **Modul Pinjaman (pengajuan → persetujuan → pencairan → angsuran)** | Domain besar sendiri (jadwal angsuran, bunga, denda, status multi-tahap) yang butuh roadmap terpisah, bukan tambahan di tengah fase simpanan | Belum pernah dirancang di dokumen manapun — murni usulan fitur baru |
| **Modul SHU (Sisa Hasil Usaha) tahunan** | Bergantung pada laporan laba-rugi dan proporsi jasa modal/jasa usaha yang belum ada datanya sama sekali di sistem saat ini (belum ada modul pinjaman, belum ada pencatatan biaya operasional) | Belum pernah dirancang — bergantung pada modul Pinjaman selesai dulu |
| **`close_membership` (pencairan simpanan Pokok/Wajib saat anggota resign)** | Aturan bisnisnya belum disepakati (apakah simpanan pokok memang boleh dicairkan penuh saat resign? apakah ada potongan? apakah perlu melunasi pinjaman dulu kalau modul pinjaman sudah ada?) — perlu diskusi domain dulu sebelum ditulis kode-nya, bukan diputuskan sepihak lewat implementasi | Disinggung evaluasi eksternal 3.3, belum pernah dirancang detail di roadmap kita |
| **Ekspor laporan (CSV/Excel/PDF) & notifikasi background task** | Fitur pendukung, tidak memengaruhi integritas data inti; lebih masuk akal dikerjakan setelah modul Pinjaman & SHU ada, supaya laporan yang diekspor memang lengkap, bukan laporan simpanan saja | Belum pernah dirancang — murni usulan fitur baru |

**Prinsip yang dipegang untuk tabel di atas:** kalau salah satu baris ini suatu saat benar-benar mau dikerjakan, perlakukan sebagai **fase baru dengan dokumen roadmap sendiri** (persis pola Fase 2A, Fase 3) — bukan diselipkan diam-diam sebagai "sekalian" di tengah mengerjakan Fase 3.2 ini. Ini menjaga agar satu fase tetap fokus satu tanggung jawab, selaras dengan Single Responsibility yang kita terapkan di level kode maupun di level dokumen.

---

## 7. Catatan Tambahan

- Dokumen evaluasi eksternal menyarankan pola `current_user.has_permission(code)` (method di object `User`) dan `AppError(message, status_code=...)` (status code sebagai parameter per pemanggilan). **Keduanya sengaja tidak diikuti** di dokumen ini — proyek kita sudah punya pola `require_permission(code)` sebagai dependency FastAPI (query ke tabel `role_permissions`, bukan method di model) dan `AppError` dengan `status_code` sebagai atribut kelas tetap per jenis error (bukan parameter). Mengikuti saran itu mentah-mentah akan menciptakan dua gaya otorisasi dan dua gaya exception yang bersaing dalam satu basis kode — persis masalah yang CP-3.2.3 di atas coba selesaikan, bukan ditambah lagi.
- Setelah Fase 3.2 selesai, seluruh test Fase 2.1 dan 3.1 **wajib** tetap hijau tanpa mengubah assertion-nya — satu-satunya test yang boleh berubah pesan/status code-nya adalah yang terkait langsung dengan Langkah 1 (presisi saldo) dan Langkah 8 (serialisasi schema), dan itu pun seharusnya berubah ke arah **lebih benar**, bukan sekadar berbeda.
- Tambahkan test baru untuk setiap endpoint baru di Langkah 4 dan 5 (`/members/me`, `/members/{id}`, `/savings/history/me`, `/savings/history/{member_id}`, `GET /members`, `DELETE /members/{id}`) mengikuti pola test IDOR/RBAC yang sudah ada di `tests/integration/test_rbac_permissions.py` dan `tests/integration/test_savings_permissions.py` — jangan membuat pola test baru, cukup perluas yang sudah terbukti jalan.
