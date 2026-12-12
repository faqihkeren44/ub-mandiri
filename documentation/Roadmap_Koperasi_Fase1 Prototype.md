# Roadmap Koperasi — Fase 1: Prototype (Langsung Terhubung Supabase)

## 1. Tujuan Fase Ini

Tujuan prototype BUKAN membuat sistem yang aman dipakai produksi. Tujuannya: kamu paham alur dasar aplikasi web (request → validasi → database → response) dan konsep dasar koperasi, dengan cara paling sederhana yang masih jujur.

Dua perubahan penting dibanding versi sebelumnya:

1. **Database langsung pakai Supabase (PostgreSQL) sejak hari pertama**, bukan SQLite. Alasannya: supaya kamu tidak perlu migrasi database nanti saat pindah ke fase Full/Advanced — database-nya sama persis, cuma fiturnya yang bertambah.
2. **Struktur folder sudah mengikuti pola layered (core/models/schemas/repositories/services/routers) sejak prototype**, bukan satu file besar yang nanti dipecah-pecah. Jumlah file memang lebih banyak, tapi kamu belajar polanya dari awal, bukan belajar ulang saat refactor.

Target waktu realistis: 2–4 minggu kalau kamu baru belajar FastAPI dari nol (sedikit lebih lama dari versi flat, karena kamu sekaligus belajar struktur layer yang benar).

Di akhir fase ini kamu harus bisa: mendaftarkan anggota, login, mencatat setoran/penarikan simpanan, dan **mengecek saldo** — semuanya lewat API yang bisa dicoba di Swagger UI (`/docs`), dengan data yang benar-benar tersimpan di database Supabase (bisa kamu lihat langsung di Table Editor Supabase).

## 2. Kenalan Dulu dengan Supabase (Sebelum Coding)

Supabase itu, untuk kebutuhan kita, bisa dianggap sebagai **"PostgreSQL yang sudah di-hosting gratis"**, lengkap dengan dashboard visual untuk melihat tabel dan data tanpa perlu buka terminal. Supabase juga punya fitur Auth dan Storage, tapi di fase prototype kita **cukup pakai database-nya saja** — autentikasi tetap kita bangun sendiri (JWT + bcrypt), supaya kamu benar-benar paham cara kerjanya, bukan cuma pakai fitur jadi.

Langkah-langkah membuat project Supabase:

1. Daftar/login di `supabase.com`.
2. Klik **New Project**. Isi nama project (mis. `koperasi-prototype`), pilih region terdekat (mis. Singapore untuk pengguna Indonesia).
3. Supabase akan minta kamu membuat **Database Password** — SIMPAN baik-baik di catatan aman. Ini password database, BUKAN password akun Supabase kamu, dan tidak ditampilkan ulang setelah ini.
4. Tunggu provisioning selesai (sekitar 1–2 menit).
5. Masuk ke **Project Settings → Database → Connection String**, pilih tab **URI**.
6. Kamu akan melihat dua pilihan koneksi:
   - **Direct connection** (port `5432`) — langsung ke database, cocok untuk development di laptop kamu. **Pakai ini dulu untuk prototype.**
   - **Transaction pooler** (port `6543`, via PgBouncer) — untuk aplikasi production dengan banyak koneksi bersamaan. Kamu akan pakai ini nanti di fase Full/Advanced saat deploy ke server sungguhan.
7. Salin connection string Direct connection-nya, lalu ganti bagian `[YOUR-PASSWORD]` dengan password database yang kamu buat di langkah 3.

Hasil akhirnya kurang lebih begini (contoh, ganti dengan milikmu):

```
postgresql+psycopg2://postgres.xxxxxxxxxx:PASSWORD_KAMU@aws-0-ap-southeast-1.pooler.supabase.com:5432/postgres
```

> **Perbaikan:** Supabase menampilkan connection string dengan skema `postgresql://` saja. Tambahkan `+psycopg2` secara eksplisit di depan `://` (jadi `postgresql+psycopg2://`) supaya SQLAlchemy dipastikan memakai driver `psycopg2-binary` yang sudah kamu install di Langkah 2 — bukan menebak driver lain yang mungkin belum terpasang.

Simpan ini sebagai `DATABASE_URL` di file `.env` — jangan pernah commit file `.env` ke Git.

## 3. Yang Perlu Dipelajari — Teknologi

Urutan belajar ini penting, jangan loncat:

1. **Python dasar lanjutan**: type hints, dataclass, `async`/`await` secukupnya untuk paham kenapa FastAPI pakai `async def`.
2. **FastAPI dasar**: routing (`@app.get`, `@app.post`), path/query parameter, `Depends()` untuk dependency injection, otomatis dokumentasi di `/docs`.
3. **Pydantic**: schema validasi input/output (`BaseModel`), ini yang membuat FastAPI otomatis menolak input salah format.
4. **SQLAlchemy ORM dasar**: `Column`, `relationship`, session, query dasar (`.filter()`, `.first()`, `.all()`) — langsung dipraktikkan ke PostgreSQL (Supabase), bukan SQLite, supaya terbiasa dengan tipe data PostgreSQL (mis. `NUMERIC` untuk uang) sejak awal.
5. **psycopg2-binary**: driver Python untuk konek ke PostgreSQL. SQLAlchemy butuh ini di belakang layar.
6. **python-dotenv**: membaca file `.env` supaya `DATABASE_URL` dan `SECRET_KEY` tidak pernah ditulis langsung di kode.
7. **Alembic dasar**: `alembic init`, `alembic revision --autogenerate`, `alembic upgrade head`. Karena sudah konek ke Supabase sejak awal, migration yang kamu jalankan di prototype ini adalah migration SUNGGUHAN yang akan terus kamu pakai dan tambah di fase berikutnya — bukan latihan yang nanti dibuang.
8. **Keamanan dasar**: hash password dengan `passlib[bcrypt]`, token JWT dengan `python-jose`.
9. **Git**: commit kecil dan sering, bukan satu commit raksasa di akhir.

Jangan pelajari dulu di fase ini: Docker, RBAC granular (roles/permissions terpisah), testing otomatis, message queue. Itu tempatnya di fase Full dan Advanced.

## 4. Yang Perlu Dipelajari — Domain Koperasi

1. **Apa itu koperasi**: badan usaha milik bersama, berdasarkan asas kekeluargaan (rujukan: UU No. 25 Tahun 1992 tentang Perkoperasian di Indonesia).
2. **Struktur organisasi dasar**: Anggota → Pengurus (menjalankan operasional) → Pengawas (mengawasi pengurus). Untuk prototype, cukup bedakan dua peran: `member` dan `admin`.
3. **Jenis simpanan dasar**:
   - **Simpanan Pokok**: dibayar sekali saat jadi anggota, biasanya tidak bisa ditarik selama masih jadi anggota.
   - **Simpanan Wajib**: dibayar rutin (bulanan), nominal tetap sesuai aturan koperasi.
   - **Simpanan Sukarela**: bebas nominal dan waktu, bisa ditarik kapan saja.
4. **Alur keanggotaan sederhana**: calon anggota mendaftar → admin menyetujui/menolak → kalau disetujui, anggota mendapat nomor anggota dan bisa mulai menyetor simpanan pokok.

Kamu tidak perlu paham SHU, pinjaman, atau RAT dulu di fase ini — itu konsep fase Full dan Advanced.

## 5. Struktur Folder (Sudah Lengkap Sejak Awal)

Ini perbedaan paling besar dari versi sebelumnya: strukturnya SAMA PERSIS polanya dengan yang akan dipakai di fase Full dan Advanced (mengikuti `Rancangan_Sistem_Koperasi_FastAPI.md` yang sudah kita diskusikan). Bedanya cuma isi tiap foldernya masih sedikit — nanti kamu TAMBAH file, bukan PINDAH-PINDAH file.

```
koperasi-prototype/
├── app/
│   ├── main.py                  # entry point, daftar semua router di sini
│   ├── core/
│   │   ├── config.py            # baca .env (DATABASE_URL, SECRET_KEY)
│   │   ├── database.py          # koneksi SQLAlchemy ke Supabase
│   │   └── security.py          # hash password, buat & cek JWT
│   ├── models/
│   │   ├── admin.py
│   │   ├── member.py
│   │   └── savings.py
│   ├── schemas/
│   │   ├── auth.py
│   │   ├── member.py
│   │   └── savings.py
│   ├── repositories/
│   │   ├── member_repository.py # query database murni, tanpa logic bisnis
│   │   └── savings_repository.py
│   ├── services/
│   │   ├── member_service.py    # logic bisnis: validasi, aturan
│   │   └── savings_service.py
│   └── routers/
│       ├── auth.py
│       ├── members.py
│       └── savings.py
├── alembic/
│   └── versions/
├── alembic.ini
├── requirements.txt
├── .env                          # DATABASE_URL, SECRET_KEY — jangan commit
├── .gitignore
└── README.md
```

Folder `tests/` sengaja belum dibuka di fase ini (itu kebiasaan yang kita bangun mulai fase Full) — tapi struktur `app/` di atas sudah final, tidak akan kamu ubah lagi strukturnya di fase berikutnya.

## 6. Memahami Tiap Layer (Untuk Pemula)

Bayangkan aplikasimu seperti restoran:

- **`routers/`** = pelayan. Tugasnya terima pesanan (HTTP request), teruskan ke dapur, lalu sajikan hasilnya ke pelanggan. Pelayan TIDAK masak sendiri — dia tidak boleh berisi logic "apakah boleh menarik simpanan wajib", dan dia juga tidak menyimpan "bentuk kartu menu" sendiri (itu tugas `schemas/`). Pelayan juga TIDAK PERNAH langsung masuk ke gudang sendiri (repository) — selalu lewat koki (service), bahkan untuk hal sesederhana login.
- **`services/`** = koki. Di sinilah aturan bisnis hidup: "simpanan wajib tidak boleh ditarik", "nomor anggota harus unik", "password dan identitas harus cocok sebelum login diizinkan". Koki yang memutuskan, bukan pelayan. Ini berlaku juga untuk endpoint yang cuma MEMBACA data (seperti cek saldo) — tetap lewat service, bukan router langsung panggil repository, supaya alurnya konsisten di semua endpoint.
- **`repositories/`** = asisten dapur yang mengambil bahan dari gudang. Tugasnya murni: "ambilkan data anggota dengan id ini", "simpan baris baru ini" — tidak ada keputusan bisnis di sini, cuma akses database.
- **`models/`** = resep/blueprint bahan apa saja yang ada di gudang (struktur tabel database).
- **`schemas/`** = kartu menu. Bentuk data yang boleh dilihat pelanggan (API) — bisa beda dari apa yang disimpan di gudang (mis. `hashed_password` tidak pernah ditampilkan di kartu menu). Aturan ini berlaku untuk SEMUA entitas tanpa kecuali — `member`, `savings`, maupun `auth` — bukan cuma yang "kelihatan penting".

Kalau suatu hari kamu bingung "kode ini sebaiknya ditaruh di mana?" — tanya dulu: ini soal menerima/mengirim HTTP (router), soal aturan bisnis (service), atau soal akses data mentah (repository)?

> **Catatan konsistensi penamaan kode:** Mulai dari bagian ini, semua identifier kode (nama fungsi, parameter, nama field) memakai bahasa Inggris — bukan campuran Indonesia-Inggris seperti `setor`, `tarik`, `jenis`, `nominal`, `saldo`. Ini praktik umum di pengembangan software apa pun, termasuk aplikasi koperasi: `deposit`, `withdraw`, `savings_type`, `amount`, `get_balance`. Dua pengecualian yang SENGAJA tetap bahasa Indonesia, bukan kelupaan:
> - **Nilai `savings_type`** (`POKOK` / `WAJIB` / `SUKARELA`) — ini istilah resmi dari UU Perkoperasian dan dipakai di pelaporan ke Dinas Koperasi, jadi tidak diterjemahkan.
> - **Pesan error yang dibaca anggota** (mis. `"Saldo tidak mencukupi"`) — itu teks antarmuka untuk manusia, bukan identifier kode, jadi mengikuti bahasa aplikasi (Indonesia), bukan bahasa kode.
>
> Sebaliknya, nilai `transaction_type` (`DEPOSIT` / `WITHDRAWAL`) diterjemahkan ke Inggris karena itu istilah teknis internal, bukan istilah regulasi.

## 7. Mulai Dari Mana (Langkah demi Langkah)

**Langkah 1 — Siapkan Supabase** (sudah dibahas di bagian 2). Pastikan kamu sudah punya `DATABASE_URL`.

**Langkah 2 — Setup project Python**

```bash
mkdir koperasi-prototype && cd koperasi-prototype
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install fastapi uvicorn sqlalchemy psycopg2-binary alembic python-dotenv pydantic-settings "passlib[bcrypt]" "bcrypt==4.0.1" python-jose
pip freeze > requirements.txt
```

> **Perbaikan:** Dua paket ditambahkan dari versi sebelumnya:
> - `pydantic-settings` — dibutuhkan oleh `app/core/config.py` di Langkah 3 (class `Settings(BaseSettings)` ada di paket ini, BUKAN di `pydantic` biasa sejak Pydantic v2). Tanpa ini, `from pydantic_settings import BaseSettings` akan error `ModuleNotFoundError`.
> - `"bcrypt==4.0.1"` — pin versi eksplisit untuk menghindari bug kompatibilitas antara `passlib` dan versi `bcrypt` terbaru (dijelaskan lebih lanjut di catatan troubleshooting Langkah 8).

**Langkah 3 — `app/core/config.py`**

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str
    secret_key: str
    access_token_expire_minutes: int = 30

    class Config:
        env_file = ".env"

settings = Settings()
```

**Langkah 4 — `app/core/database.py`**

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from app.core.config import settings

# pool_pre_ping=True penting untuk koneksi cloud seperti Supabase:
# koneksi yang menganggur terlalu lama bisa diputus server, baris ini
# membuat SQLAlchemy mengecek dulu sebelum pakai koneksi lama.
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

**Langkah 5 — Model** (contoh `app/models/member.py`)

```python
from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from app.core.database import Base

class Member(Base):
    __tablename__ = "members"

    id = Column(Integer, primary_key=True)
    member_number = Column(String(20), unique=True, nullable=True)
    full_name = Column(String(100), nullable=False)
    identity_number = Column(String(20), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    status = Column(String(20), nullable=False, default="PENDING")  # PENDING/ACTIVE/REJECTED
    created_at = Column(DateTime(timezone=True), server_default=func.now())
```

Berikut contoh lengkap untuk dua model lainnya, mengikuti pola yang sama dengan `Member` di atas — supaya kamu tidak menebak-nebak kolom apa saja yang perlu ditulis.

**`app/models/admin.py`**

```python
from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from app.core.database import Base

class Admin(Base):
    __tablename__ = "admins"

    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
```

Sengaja dibuat sebagai tabel TERPISAH dari `Member`, bukan satu tabel `users` dengan kolom `role`. Alasannya: di fase Prototype belum ada RBAC, jadi dua tabel terpisah (`admins` vs `members`) adalah cara paling sederhana untuk membedakan "siapa yang login sebagai apa" — kamu akan menyatukannya di bawah payung `users` + `roles` nanti di fase Full, bukan sekarang.

**`app/models/savings.py`**

```python
from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey
from sqlalchemy.sql import func
from app.core.database import Base

class SavingsRecord(Base):
    __tablename__ = "savings_records"

    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    savings_type = Column(String(20), nullable=False)       # POKOK / WAJIB / SUKARELA
    transaction_type = Column(String(10), nullable=False)   # DEPOSIT / WITHDRAWAL
    amount = Column(Numeric(12, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
```

Tiga hal yang perlu kamu perhatikan di model ini, bukan cuma disalin:

- **`Numeric(12, 2)`, bukan `Float`** — untuk nominal uang, `Float` bisa menghasilkan pembulatan yang salah (mis. `0.1 + 0.2` tidak selalu persis `0.3` di floating point). `Numeric` di PostgreSQL menyimpan angka desimal secara presisi, wajib dipakai untuk apa pun yang berhubungan dengan uang.
- **`ForeignKey("members.id")`** — ini yang membuat `member_id` di tabel ini benar-benar terhubung ke tabel `members`, bukan sekadar angka bebas. Kalau kamu coba masukkan `member_id` yang tidak ada di tabel `members`, PostgreSQL akan menolak otomatis.
- **`index=True` pada `member_id`** — karena query yang paling sering kamu jalankan nanti adalah "ambil semua transaksi simpanan milik anggota ini" (`WHERE member_id = ...`), index ini membuat query tersebut cepat walau datanya sudah banyak.

Satu perubahan nama dari versi sebelumnya: kolom ini dinamai `savings_type`, bukan `type` polos — karena `type` adalah nama bawaan Python (`type()`), menamainya persis `type` berpotensi membingungkan atau bentrok di kode lain yang memanggil `type()` untuk keperluan aslinya. `savings_type` juga lebih jelas dibaca tanpa perlu buka definisi tabelnya dulu.

> **Perhatian:** kalau kamu sempat menjalankan `alembic upgrade head` SEBELUM perubahan nama `type` → `savings_type` ini, tabel `savings_records` yang sudah ada di Supabase masih punya kolom lama bernama `type`. Jalankan `alembic revision --autogenerate -m "rename type to savings_type"` lalu `alembic upgrade head` lagi untuk menyinkronkan tabel sungguhan dengan model ini — jangan cuma mengandalkan perubahan di kode Python saja. Mismatch seperti ini yang paling sering menyebabkan error `500 Internal Server Error` generik saat endpoint `deposit`/`withdraw` dipanggil.

Ingat: tabel ini **tidak punya kolom `balance`**. Saldo tetap dihitung dengan `SUM()` atas baris-baris di tabel ini saat dibutuhkan (dijelaskan di bagian 8) — jangan tergoda menambah kolom `balance` sendiri di `SavingsRecord`, walau terasa lebih "praktis", karena itu membuka risiko saldo tidak sinkron dengan riwayat transaksinya.

**Konvensi penamaan: `id`, `member_number`, dan `member_id` — kenapa bukan satu nama saja**

Tiga kolom ini sering bikin bingung pemula karena namanya mirip tapi fungsinya beda:

| Kolom | Letak | Fungsi |
|---|---|---|
| `id` | tabel `members` | Primary key — identitas teknis `Member` itu sendiri. Konvensi di seluruh proyek ini: primary key SELALU dinamai `id` polos, bukan `member_id`, karena nama tabelnya sendiri sudah menunjukkan konteksnya (tidak perlu diulang di nama kolom). |
| `member_number` | tabel `members` | Identitas bisnis yang ditampilkan ke anggota (mis. `UB2026-003`), baru terisi setelah admin approve. Beda dari `id` yang murni teknis (auto increment, tidak pernah ditampilkan ke anggota). |
| `member_id` | tabel LAIN yang terhubung ke anggota (mis. `savings_records` di atas) | Foreign key yang menunjuk ke `members.id`. Konvensinya: `<nama_tabel_tunggal>_id`, letaknya di tabel yang MEREFERENSIKAN `Member`, bukan di tabel `Member` itu sendiri. |

Jadi kalau kamu bertanya "kenapa model `Member` tidak punya kolom `member_id`?" — jawabannya: karena `member_id` memang bukan tempatnya di sana. Kolom itu baru muncul di tabel lain (seperti `SavingsRecord`) yang butuh menunjuk balik ke anggota mana pemilik baris itu. Query yang memanfaatkan relasi ini nanti akan terlihat seperti `db.query(SavingsRecord).filter(SavingsRecord.member_id == member.id)` — dua kolom beda nama tapi nilainya memang harus cocok, itulah esensi foreign key.

**Kenapa `member_number` tidak dijadikan primary key saja?**

Ini soal yang dalam desain database disebut **surrogate key** (`id` — buatan, tidak punya arti bisnis) vs **natural/business key** (`member_number` — berarti sesuatu di dunia nyata). Ada tiga alasan kenapa `id` yang dipilih jadi primary key, bukan `member_number`:

1. **`member_number` boleh kosong (`nullable=True`), primary key tidak boleh.** Saat anggota baru mendaftar (`status="PENDING"`), `member_number` belum ada isinya — baru terisi setelah admin approve (lihat alur di bagian 4). Tapi baris `Member`-nya sendiri harus sudah tersimpan di database sejak saat mendaftar, supaya admin bisa melihat dan memprosesnya. Kalau `member_number` dijadikan primary key, anggota berstatus `PENDING` tidak akan bisa disimpan sama sekali.
2. **Business key berpotensi berubah, primary key sebaiknya tidak pernah berubah.** Kalau suatu hari koperasi mengganti format nomor anggota, atau admin perlu mengoreksi nomor yang salah input, primary key yang dipakai sebagai jangkar relasi (`savings_records.member_id`) idealnya tidak ikut berubah. `id` sebagai surrogate key tidak merepresentasikan apa pun di dunia nyata, jadi aman dijadikan jangkar tetap — mengubah `member_number` tidak memengaruhi relasi mana pun.
3. **Performa.** `id` berupa integer (ukuran tetap, kecil) lebih cepat untuk index dan join dibanding string `member_number` (ukuran variabel, lebih besar) — berpengaruh terutama saat `savings_records` di-join ke `members` dan datanya sudah banyak.

`member_number` tetap dijaga unik (`unique=True`) supaya tidak ada dua anggota dengan nomor sama, tapi dia bukan jangkar relasi antar tabel — itu tugas `id`.

**Langkah 6 — Jalankan migration ke Supabase**

```bash
alembic init alembic
```

> **Perbaikan:** Perintah sebelumnya cuma bilang "edit `alembic/env.py`" tanpa detail. Berikut yang persis perlu kamu ubah.

Buka `alembic/env.py`. Cari baris `config = context.config` (sudah ada dari template bawaan Alembic), lalu tambahkan persis setelahnya:

```python
import os, sys
sys.path.append(os.getcwd())  # supaya "app" bisa diimport dari sini

from app.core.config import settings
from app.core.database import Base
from app.models.member import Member
from app.models.admin import Admin
from app.models.savings import SavingsRecord

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url)
```

Lalu cari baris `target_metadata = None` (juga bawaan template), ganti jadi:

```python
target_metadata = Base.metadata
```

Dua hal yang perlu kamu pahami dari edit ini, bukan cuma disalin:

- **Import tiap model** (`Member`, `Admin`, `SavingsRecord`) wajib ada di `env.py`, meski terlihat tidak dipakai langsung. Alembic mendeteksi tabel apa saja yang harus dibuat lewat `Base.metadata` — dan `Base.metadata` baru "tahu" soal tabel `members`/`admins`/`savings_records` kalau class modelnya pernah di-import di suatu tempat sebelum `target_metadata` dibaca.
- **`config.set_main_option("sqlalchemy.url", settings.database_url)`** membuat Alembic memakai `DATABASE_URL` yang sama dari `.env`, bukan URL terpisah yang harus kamu tulis manual di `alembic.ini`.

Setelah env.py diedit, jalankan:

```bash
alembic revision --autogenerate -m "create members, admins, savings tables"
alembic upgrade head
```

Setelah ini, buka dashboard Supabase → **Table Editor** — kamu akan langsung melihat tabel `members`, `admins`, `savings_records` di sana. Ini salah satu keuntungan besar pakai Supabase sejak awal: kamu bisa lihat data secara visual tanpa perlu `psql`.

**Langkah 7 — Schema, repository, service, router (Member)**

Untuk tiap entitas (member, savings, auth), ikuti pola yang sama:

```python
# app/schemas/member.py
from pydantic import BaseModel

class MemberCreate(BaseModel):
    full_name: str
    identity_number: str
    password: str

class MemberOut(BaseModel):
    id: int
    member_number: str | None
    full_name: str
    status: str

    class Config:
        from_attributes = True
```

```python
# app/repositories/member_repository.py
from sqlalchemy.orm import Session
from app.models.member import Member

def create(db: Session, member: Member) -> Member:
    db.add(member)
    db.commit()
    db.refresh(member)
    return member

def get_by_identity_number(db: Session, identity_number: str) -> Member | None:
    return db.query(Member).filter(Member.identity_number == identity_number).first()
```

```python
# app/services/member_service.py
from sqlalchemy.orm import Session
from app.core.security import hash_password, verify_password
from app.models.member import Member
from app.repositories import member_repository
from app.schemas.member import MemberCreate

def register_member(db: Session, data: MemberCreate) -> Member:
    if member_repository.get_by_identity_number(db, data.identity_number):
        raise ValueError("Nomor identitas sudah terdaftar")
    member = Member(
        full_name=data.full_name,
        identity_number=data.identity_number,
        hashed_password=hash_password(data.password),
    )
    return member_repository.create(db, member)

def authenticate_member(db: Session, identity_number: str, password: str) -> Member:
    member = member_repository.get_by_identity_number(db, identity_number)
    if not member or not verify_password(password, member.hashed_password):
        raise ValueError("Nomor identitas atau password salah")
    return member
```

> **Perbaikan:** Fungsi `authenticate_member` ditambahkan di sini. Sebelumnya, logic "cari anggota lalu cocokkan password" ini tertulis LANGSUNG di `routers/auth.py`, memanggil `member_repository` dari router — melanggar aturan "router tidak pernah memanggil repository langsung" yang sudah kita pegang sejak bagian 6. Sekarang logic itu pindah ke `member_service.py`, di tempat yang seharusnya: aturan bisnis "identitas dan password harus cocok" adalah keputusan, bukan sekadar query, jadi tempatnya di koki (service), bukan di pelayan (router) atau asisten gudang (repository).

```python
# app/routers/members.py — router SENGAJA tipis, cuma teruskan ke service
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.schemas.member import MemberCreate, MemberOut
from app.services import member_service

router = APIRouter(prefix="/members", tags=["members"])

@router.post("/register", response_model=MemberOut)
def register(data: MemberCreate, db: Session = Depends(get_db)):
    try:
        return member_service.register_member(db, data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
```

Perhatikan alurnya: **router** terima request lalu panggil **service**, **service** menjalankan aturan bisnis (cek duplikat, hash password) lalu panggil **repository**, **repository** yang sentuh database. Pola ini kamu ulang untuk setiap fitur (login, catat setoran, cek saldo, dll) — termasuk fitur yang kita bangun berikutnya di Langkah 7b dan 8b, TANPA pengecualian.

**Langkah 7b — Schema, repository, service, router (Savings)**

> **Perbaikan:** Tiga hal diperbaiki/ditambahkan dari versi sebelumnya:
> 1. Skema request (`SavingsRequest`) sebelumnya tertulis langsung di `routers/savings.py` — itu inkonsisten dengan pola `schemas/` yang sudah benar dipakai untuk Member. Sekarang dipindah ke `app/schemas/savings.py`, sesuai struktur folder di bagian 5.
> 2. Nama fungsi dan field disamakan ke bahasa Inggris (`deposit`/`withdraw`/`savings_type`/`amount`/`get_balance`), konsisten dengan catatan penamaan di bagian 6.
> 3. **Ditambahkan endpoint `GET /savings/balance`** — sebelumnya satu-satunya cara mengecek saldo adalah lewat query SQL manual ke Supabase, padahal `get_balance` sudah ada di repository sejak awal, cuma belum pernah "disambungkan" ke API.

```python
# app/schemas/savings.py
from pydantic import BaseModel

class SavingsRequest(BaseModel):
    member_id: int
    savings_type: str   # POKOK / WAJIB / SUKARELA
    amount: float

class BalanceResponse(BaseModel):
    member_id: int
    savings_type: str
    balance: float
```

```python
# app/repositories/savings_repository.py
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.savings import SavingsRecord

def create(db: Session, record: SavingsRecord) -> SavingsRecord:
    db.add(record)
    db.commit()
    db.refresh(record)
    return record

def get_balance(db: Session, member_id: int, savings_type: str) -> float:
    deposits = db.query(func.coalesce(func.sum(SavingsRecord.amount), 0)).filter(
        SavingsRecord.member_id == member_id,
        SavingsRecord.savings_type == savings_type,
        SavingsRecord.transaction_type == "DEPOSIT",
    ).scalar()
    withdrawals = db.query(func.coalesce(func.sum(SavingsRecord.amount), 0)).filter(
        SavingsRecord.member_id == member_id,
        SavingsRecord.savings_type == savings_type,
        SavingsRecord.transaction_type == "WITHDRAWAL",
    ).scalar()
    return float(deposits - withdrawals)
```

```python
# app/services/savings_service.py
from sqlalchemy.orm import Session
from app.models.savings import SavingsRecord
from app.repositories import savings_repository

def deposit(db: Session, member_id: int, savings_type: str, amount: float) -> SavingsRecord:
    record = SavingsRecord(
        member_id=member_id, savings_type=savings_type,
        transaction_type="DEPOSIT", amount=amount,
    )
    return savings_repository.create(db, record)

def withdraw(db: Session, member_id: int, savings_type: str, amount: float) -> SavingsRecord:
    if savings_type == "WAJIB":
        raise ValueError("Simpanan wajib tidak bisa ditarik")
    balance = savings_repository.get_balance(db, member_id, savings_type)
    if amount > balance:
        raise ValueError("Saldo tidak mencukupi")
    record = SavingsRecord(
        member_id=member_id, savings_type=savings_type,
        transaction_type="WITHDRAWAL", amount=amount,
    )
    return savings_repository.create(db, record)

def get_balance(db: Session, member_id: int, savings_type: str) -> float:
    return savings_repository.get_balance(db, member_id, savings_type)
```

```python
# app/routers/savings.py — hanya import schema + teruskan ke service, tidak ada class di sini
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.schemas.savings import SavingsRequest, BalanceResponse
from app.services import savings_service

router = APIRouter(prefix="/savings", tags=["savings"])

@router.post("/deposit")
def deposit(data: SavingsRequest, db: Session = Depends(get_db)):
    record = savings_service.deposit(db, data.member_id, data.savings_type, data.amount)
    return {"id": record.id, "status": "recorded"}

@router.post("/withdraw")
def withdraw(data: SavingsRequest, db: Session = Depends(get_db)):
    try:
        record = savings_service.withdraw(db, data.member_id, data.savings_type, data.amount)
        return {"id": record.id, "status": "recorded"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/balance", response_model=BalanceResponse)
def get_balance(member_id: int, savings_type: str, db: Session = Depends(get_db)):
    balance = savings_service.get_balance(db, member_id, savings_type)
    return BalanceResponse(member_id=member_id, savings_type=savings_type, balance=balance)
```

Perhatikan beberapa hal:

- Aturan "simpanan wajib tidak bisa ditarik" dan "saldo tidak boleh minus" hidup di `savings_service.py`, BUKAN di router — ini konsisten dengan analogi "koki yang memutuskan" di bagian 6. Pesan error (`"Simpanan wajib tidak bisa ditarik"`, `"Saldo tidak mencukupi"`) tetap bahasa Indonesia — itu teks yang dibaca anggota, bukan identifier kode.
- `GET /savings/balance` memakai **query parameter** (`?member_id=1&savings_type=SUKARELA`), bukan body JSON — ini konvensi HTTP yang wajar: `GET` tidak membawa body, jadi parameter dikirim lewat URL. Di Swagger UI, kamu akan melihat dua kotak input terpisah untuk endpoint ini, bukan satu kotak JSON seperti di `POST`.
- `savings_service.get_balance` di sini cuma meneruskan ke repository tanpa logic tambahan — terlihat seperti lapisan yang "tidak perlu". Tapi tetap dipertahankan supaya router TIDAK PERNAH memanggil repository langsung, di endpoint mana pun. Konsistensi ini penting: begitu ada SATU endpoint yang "boleh" lompat layer karena "kan cuma baca data", aturan itu akan terasa boleh dilanggar lagi di tempat lain nanti.

**Langkah 8 — `app/core/security.py`** (hash password + JWT, dipakai `auth.py` dan `members.py`)

```python
from datetime import datetime, timedelta
from passlib.context import CryptContext
from jose import jwt
from app.core.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def hash_password(password: str) -> str:
    return pwd_context.hash(password)

def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)

def create_access_token(subject: str) -> str:
    expire = datetime.utcnow() + timedelta(minutes=settings.access_token_expire_minutes)
    return jwt.encode({"sub": subject, "exp": expire}, settings.secret_key, algorithm="HS256")
```

> **Perbaikan — troubleshooting `password cannot be longer than 72 bytes`:** Kalau kamu dapat error ini padahal password yang dikirim pendek (mis. hanya `"string"`), itu **bukan password kamu yang salah**. ini bug kompatibilitas yang dikenal luas antara `passlib` versi 1.7.4 dan `bcrypt` versi 4.1 ke atas — versi `bcrypt` terbaru menghapus atribut internal (`__about__`) yang dipakai `passlib` untuk mendeteksi versinya, sehingga `passlib` salah membaca batas panjang password meski inputnya pendek.
>
> Solusinya: pastikan `bcrypt` terinstall persis versi `4.0.1` (sudah ditambahkan di perintah Langkah 2). Kalau kamu sudah terlanjur install versi lain:
>
> ```bash
> pip uninstall bcrypt -y
> pip install "bcrypt==4.0.1"
> ```
>
> Lalu jalankan `pip show bcrypt` untuk memastikan versinya `4.0.1`, bukan versi yang lebih baru.

**Langkah 8b — Schema dan router Auth (login)**

> **Perbaikan:** Dua hal diperbaiki dari versi sebelumnya:
> 1. `LoginRequest` dan `LoginResponse` sebelumnya tertulis langsung di `routers/auth.py` — inkonsistensi yang sama dengan `SavingsRequest` di Langkah 7b. Sekarang dipindah ke `app/schemas/auth.py`, supaya SEMUA bentuk data request/response ada di `schemas/`, tanpa kecuali.
> 2. **Router ini sebelumnya memanggil `member_repository` langsung**, melompati service — pelanggaran terhadap aturan "router tidak pernah memanggil repository langsung" yang sudah kita tetapkan sejak bagian 6, meski aturan itu kebetulan tidak pernah dilanggar di contoh lain. Sekarang diperbaiki: router memanggil `member_service.authenticate_member` (lihat Langkah 7), bukan `member_repository` secara langsung.

```python
# app/schemas/auth.py
from pydantic import BaseModel

class LoginRequest(BaseModel):
    identity_number: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
```

```python
# app/routers/auth.py — sekarang benar-benar tipis: tidak ada class, tidak ada akses repository
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import create_access_token
from app.services import member_service
from app.schemas.auth import LoginRequest, LoginResponse

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/login", response_model=LoginResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    try:
        member = member_service.authenticate_member(db, data.identity_number, data.password)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    token = create_access_token(subject=str(member.id))
    return LoginResponse(access_token=token)
```

Bandingkan dengan versi sebelumnya: router ini sekarang tidak lagi meng-import `member_repository` maupun `verify_password` sama sekali — keduanya cuma dipakai oleh `member_service.authenticate_member`. Router hanya tahu "panggil service, kalau gagal lempar 401, kalau berhasil buat token" — persis peran "pelayan" yang dijelaskan di bagian 6, tanpa pengecualian.

**Langkah 9 — `app/main.py`** (rangkai semua router)

```python
from fastapi import FastAPI
from app.routers import auth, members, savings

app = FastAPI(title="Koperasi Prototype")
app.include_router(auth.router)
app.include_router(members.router)
app.include_router(savings.router)
```

**Langkah 10 — Jalankan dan uji**

```bash
uvicorn app.main:app --reload
```

> **Perbaikan:** Langkah ini diperluas jadi panduan klik-demi-klik, supaya kamu tidak menebak-nebak apa yang harus diisi di Swagger UI.

**1. Buka Swagger UI**

```
http://localhost:8000/docs
```

**2. Daftarkan satu anggota dulu (`POST /members/register`)**

Klik endpoint ini → **Try it out** → isi body:

```json
{
  "full_name": "Alif",
  "identity_number": "123456",
  "password": "rahasia123"
}
```

Klik **Execute**. Responsnya (`MemberOut`) akan berisi `id` — **catat angka ini**, itu yang dipakai sebagai `member_id` di langkah berikutnya. Misalkan hasilnya `"id": 1`.

**3. Test `POST /savings/deposit`**

Body-nya pakai `member_id` dari langkah 2:

```json
{
  "member_id": 1,
  "savings_type": "POKOK",
  "amount": 100000
}
```

Kalau berhasil, responsnya `{"id": ..., "status": "recorded"}`. Coba lagi dengan `savings_type` lain (`"WAJIB"`, `"SUKARELA"`) untuk memastikan ketiganya bisa dicatat.

**4. Test `POST /savings/withdraw` — dua skenario yang HARUS kamu coba, bukan cuma yang berhasil**

Skenario gagal (sesuai aturan bisnis):

```json
{
  "member_id": 1,
  "savings_type": "WAJIB",
  "amount": 50000
}
```

Harus menghasilkan `400 Bad Request` dengan detail `"Simpanan wajib tidak bisa ditarik"` — ini membuktikan aturan di `savings_service.py` benar-benar jalan, bukan cuma ada di kode tapi tidak tereksekusi.

Skenario gagal kedua — saldo tidak cukup:

```json
{
  "member_id": 1,
  "savings_type": "SUKARELA",
  "amount": 999999999
}
```

Harus menghasilkan `400` dengan `"Saldo tidak mencukupi"`.

Skenario berhasil:

```json
{
  "member_id": 1,
  "savings_type": "SUKARELA",
  "amount": 20000
}
```

(Dengan catatan kamu sudah pernah deposit `SUKARELA` lebih dulu di langkah 3, supaya saldonya cukup.)

**5. Test `GET /savings/balance`**

Klik endpoint ini → **Try it out** → isi dua kotak parameter (bukan body JSON, karena ini `GET`):

```
member_id: 1
savings_type: SUKARELA
```

Klik **Execute**. Hasilnya harus `100000 - 20000 = 80000`, sesuai deposit dan withdraw yang kamu lakukan di langkah 3 dan 4. Kalau angkanya tidak cocok dengan hitungan manual, itu tanda ada bug di logic `get_balance` — cek lagi filter `transaction_type` di `savings_repository.py`.

**6. Verifikasi di Supabase, jangan cuma percaya respons API**

Buka **Table Editor → `savings_records`** di dashboard Supabase. Kamu harus melihat baris-baris dengan `transaction_type` `DEPOSIT`/`WITHDRAWAL` sesuai yang kamu coba, dan `member_id` yang cocok. Ini langkah yang sering dilewatkan pemula — respons API bisa saja terlihat sukses padahal yang tersimpan di database salah (misal gara-gara kolom ketukar atau rusak akibat perubahan nama kolom yang belum di-migration).

## 8. Rancangan Sistem (Inti)

Tabel minimal, sekarang hidup di PostgreSQL (Supabase), bukan SQLite:

- `admins` (id, username, hashed_password)
- `members` (id, member_number, full_name, identity_number, hashed_password, status, created_at)
- `savings_records` (id, member_id, savings_type, transaction_type, amount, created_at)

Belum ada tabel `roles`/`permissions` (cukup dua tabel `admins` vs `members`), belum ada `audit_logs`, belum ada ledger dua sisi. Ini keputusan sadar untuk fase ini — fondasi layer-nya sudah benar, tapi fiturnya sengaja ditahan dulu.

## 9. Catatan Tambahan

- **Yang BOLEH "kurang lengkap" di fase ini**: hitung saldo on-the-fly dari `SUM()`, tidak ada audit log, tidak ada soft delete, JWT tanpa refresh token, tidak ada RBAC granular.
- **Yang TIDAK BOLEH dilewatkan walau prototype**: password tetap di-hash, validasi input tetap pakai Pydantic, `.env` tidak pernah di-commit ke Git (tambahkan ke `.gitignore` dari awal), dan koneksi ke Supabase tetap pakai `pool_pre_ping=True` supaya tidak sering error "connection closed" saat development.
- **Konsistensi penamaan kode**: semua identifier (fungsi, parameter, nama field) bahasa Inggris, kecuali nilai domain yang memang istilah resmi koperasi (`POKOK`/`WAJIB`/`SUKARELA`) dan teks yang dibaca anggota (pesan error). Pegang aturan ini juga saat kamu menambah fitur sendiri di luar dokumen ini.
- **Semua bentuk data request/response hidup di `schemas/`, tanpa kecuali** — termasuk `auth`, bukan cuma `member` dan `savings`. Kalau nanti kamu menambah entitas baru sendiri, taruh `BaseModel`-nya di `schemas/<nama_entitas>.py` sejak awal, jangan tunda menaruhnya langsung di router dulu lalu "nanti dirapikan".
- **Router tidak pernah memanggil repository langsung, tanpa pengecualian** — bahkan untuk endpoint `GET` yang cuma membaca data (`/savings/balance`), dan bahkan untuk login (`/auth/login`, lihat perbaikan di Langkah 8b). Setiap kali kamu menulis router baru dan tergoda meng-import sesuatu dari `repositories/`, itu sinyal untuk berhenti dan pindahkan logic itu ke service dulu.
- **Kalau mengubah nama kolom di model, jangan lupa jalankan migration baru** (`alembic revision --autogenerate` + `alembic upgrade head`) — perubahan di kode Python saja tidak mengubah tabel sungguhan di Supabase, dan mismatch ini akan muncul sebagai `500 Internal Server Error` yang generik, bukan pesan yang jelas.
- `member_number` dijaga unik tapi bukan primary key — `id` tetap jadi jangkar relasi antar tabel (lihat penjelasan surrogate key vs business key di bagian 7, Langkah 5).
- Karena struktur foldernya sudah final sejak sekarang, naik ke fase Full nanti **tidak akan ada langkah "migrasi database" atau "pisahkan file"** lagi — begitu dokumen Fase 2: Full direvisi menyusul, kamu tinggal lanjut menambah fitur (RBAC, audit log, ledger) di struktur yang sama persis.
- Kalau prototype ini sudah jalan dan kamu paham tiap barisnya (bukan sekadar copy-paste), itu tandanya kamu siap lanjut ke Fase 2: Full.
