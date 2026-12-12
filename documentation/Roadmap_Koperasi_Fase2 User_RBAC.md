# Roadmap Koperasi — Fase 2 (Bagian A): RBAC & Manajemen Keanggotaan
### Versi Lengkap — dengan Penjelasan Detail & Kode

> Catatan editorial: dokumen ini adalah versi *diperkaya* dari `Roadmap_Koperasi_Fase2_User_RBAC.md`. Isinya sama persis cakupannya (RBAC + keanggotaan), tapi setiap langkah sekarang disertai kode konkret, penjelasan "kenapa", dan beberapa catatan tambahan dari sisi review senior engineer. Bagian Simpanan & Ledger (savings_type → tabel master, savings_accounts, ledger_entries) **sengaja tidak diulang di sini** — itu domain Fase 2 Bagian B, biar dokumen ini tetap fokus pada satu tanggung jawab: identitas, otorisasi, dan siklus hidup keanggotaan.

---

## 1. Tujuan

Bagian ini mengubah pembedaan "admin polos vs member" dari Fase 1.5 (trik prefix token `"admin:"` di `get_current_admin_id`) menjadi **RBAC sesungguhnya berbasis tabel** (`users` / `roles` / `permissions`). Selain itu:

- Memformalkan `Member.status` dari `String` bebas jadi `ENUM` Postgres.
- Memperbaiki race condition pada penomoran anggota (`generate_member_number`) dengan row locking.
- Menambahkan soft delete pada data anggota.
- Membangun fondasi `audit_logs`, dimulai dari aksi approve/reject anggota.

**Kenapa ini penting secara arsitektur:** trik `"admin:"` di Fase 1.5 adalah *technical debt yang disengaja* — cukup untuk prototype dua peran (admin vs member), tapi tidak akan bisa berkembang begitu organisasi butuh peran lebih granular (Bendahara, Sekretaris, dst). Kalau dibiarkan, setiap peran baru akan berarti menambah `if/elif` baru di kode otorisasi — melanggar *Open/Closed Principle*: kode yang mestinya tertutup untuk perubahan (logic otorisasi) malah harus diubah setiap kali ada kebutuhan bisnis baru (peran baru). RBAC berbasis tabel memindahkan titik perubahan itu dari **kode** ke **data**.

**Asumsi awal yang menjadi dasar seluruh langkah:** Fase 1 dan Fase 1.5 sudah selesai secara struktur (skema, endpoint, dan layering tersedia), tetapi tabel `admins` dan `members` **benar-benar kosong**: masing-masing memiliki `COUNT(*) = 0`. Belum ada akun admin maupun anggota yang digunakan orang.

Konsekuensinya, perubahan pada bagian ini adalah **migrasi skema, bukan migrasi data akun**. Tidak ada akun lama yang dipindahkan dari `admins` ke `users`, tidak ada password hash lama yang perlu dipertahankan, dan tidak ada data anggota lama yang perlu dikonversi. Tabel `users` dan relasi RBAC dibuat terlebih dahulu; setelah itu SUPERADMIN pertama dibuat secara eksplisit melalui proses bootstrap. Jadi, database memang kosong pada kondisi awal, tetapi tidak dimaksudkan tetap tanpa akun setelah bootstrap selesai.

**Aturan data awal:**
- Sebelum migration/bootstrap: `admins = 0` baris dan `members = 0` baris.
- Migration tidak boleh membuat akun admin, akun anggota, atau anggota dummy.
- Seed migration hanya boleh mengisi data referensi RBAC yang stabil, yaitu role dan permission; bukan akun pengguna.
- Setelah skema siap, `seed_superadmin.py` membuat satu akun SUPERADMIN pertama secara eksplisit. Ini adalah proses bootstrap terpisah, bukan data admin lama yang dimigrasikan.
- Tidak ada anggota yang dibuat otomatis. Baris `members` baru muncul ketika seseorang mendaftar sebagai anggota melalui alur aplikasi.

Jika kondisi database ternyata berbeda dan salah satu tabel berisi data, hentikan prosedur ini. Jangan menjalankan migration penghapusan dengan asumsi tabel kosong.

---

## 2. Cakupan

- Desain skema RBAC: `users`, `roles`, `permissions`, `user_roles`, `role_permissions`.
- Karena `admins` dan `members` masih kosong, **tidak ada migrasi data akun**. Migration hanya mengubah struktur: menghubungkan `members` ke `users` melalui `user_id`, menghapus kolom autentikasi lama dari `members`, dan menghapus tabel `admins`. Tidak boleh ada akun admin/member dummy yang disisipkan oleh migration.
- Pensiunkan `admin_repository.py`, `admin_service.py`, `routers/admin.py`, dan `scripts/create_admin.py`. Gunakan `scripts/seed_superadmin.py` sebagai **proses bootstrap satu kali yang eksplisit** untuk membuat SUPERADMIN pertama; script ini bukan migrasi akun lama.
- Satukan endpoint login (satu bentuk request untuk semua jenis user).
- Ganti dependency otorisasi lama (trik prefix token) dengan pengecekan permission sesungguhnya ke tabel `role_permissions`.
- Pindahkan endpoint approval anggota (lihat pending / setujui / tolak) dari router admin ke router keanggotaan, masing-masing dilindungi permission granular tersendiri.
- Formalkan `Member.status` jadi `ENUM` Postgres (`PENDING` / `ACTIVE` / `REJECTED`).
- Perbaiki `generate_member_number` dengan row locking lewat tabel counter khusus per tahun.
- Tambahkan soft delete pada `Member`.
- Bangun `audit_logs` dan catat aksi approve/reject anggota.

---

## 3. Yang Perlu Dipelajari — Teknologi

### 3.1 RBAC: relasi many-to-many lewat tabel pivot

`users` ↔ `roles` ↔ `permissions`, dihubungkan lewat dua tabel pivot: `user_roles` dan `role_permissions`. Satu user bisa punya banyak role, satu role bisa dipakai banyak user — begitu juga role ke permission. Ini pola standar RBAC yang membuat pertanyaan "apakah user ini boleh melakukan X?" menjadi **query terhadap data**, bukan pengecekan `if` terhadap sebuah konstanta di kode.

### 3.2 Kapan pakai `ENUM`, kapan pakai tabel master

Ini pelajaran paling penting di bagian ini, karena dua-duanya dipakai berdampingan untuk kasus yang berbeda:

| Kriteria | `ENUM` Python/Postgres | Tabel master |
|---|---|---|
| Siapa yang menentukan nilainya | Ditentukan dari luar kode: hukum/regulasi (UU Perkoperasian) | Ditentukan organisasi sendiri |
| Seberapa sering berubah | Nyaris tidak pernah | Bisa bertambah kapan saja |
| Contoh di proyek ini | `transaction_type`, `MemberStatus` | `roles`, `permissions` (dan `savings_types` di Bagian B) |
| Cara menambah nilai baru | Migration skema baru | `INSERT` biasa, tanpa migration |

Status keanggotaan (`PENDING`/`ACTIVE`/`REJECTED`) masuk `ENUM` karena himpunan nilainya tertutup dan tidak akan berubah sesuka pengurus. Sebaliknya, daftar role (`SUPERADMIN`, `ANGGOTA`, nanti mungkin `BENDAHARA`, `SEKRETARIS`) **harus** tabel, karena kalau suatu hari pengurus butuh role baru, itu seharusnya cukup `INSERT INTO roles`, bukan deploy ulang aplikasi dengan migration baru.

### 3.3 Alembic: kenapa di bagian ini cukup migrasi skema saja

Alembic yang kamu pakai sejak Fase 1.5 sejauh ini baru dipakai untuk mengubah struktur tabel — **migrasi skema** (`CREATE TABLE`, `ADD COLUMN`, `ALTER COLUMN`, `DROP TABLE`). Karena `admins` dan `members` pada kondisi ini masih kosong, perubahan pada bagian ini dilakukan lewat migration Alembic. Tidak diperlukan script Python manual untuk memindahkan akun per baris, karena memang tidak ada akun lama yang harus dipindahkan. Script `seed_superadmin.py` memiliki tanggung jawab berbeda: membuat akun operasional pertama setelah skema siap, bukan memigrasikan data lama.

Aturan praktis untuk diingat ke depannya (relevan lagi begitu aplikasi ini sudah dipakai sungguhan dan perlu migrasi struktur lagi): kalau perubahan bisa ditulis sebagai satu `UPDATE`/`INSERT ... SELECT` SQL atas data yang **sudah ada**, taruh di migration Alembic. Kalau butuh keputusan per baris atau memanggil fungsi Python (hashing, dsb.) atas data yang sudah ada, taruh di script manual terpisah yang dijalankan sekali secara sadar, bukan lewat `alembic upgrade head`. Untuk kondisi dokumen ini, script migrasi data akun **tidak diperlukan dan tidak dibuat**.

### 3.4 Row locking dasar: `SELECT ... FOR UPDATE`

Dipakai di sini untuk kasus paling sederhana: mencegah dua `approve_member` yang berjalan nyaris bersamaan mendapat nomor anggota yang sama. Ini **pengantar**; teknik yang sama akan kamu pakai jauh lebih intensif saat membangun ledger dua sisi di Fase Advanced (di mana row locking menjaga agar saldo tidak dibaca/ditulis oleh dua transaksi konkuren secara tidak konsisten).

### 3.5 Soft delete

Mengganti `DELETE FROM members` dengan `UPDATE members SET deleted_at = now()`. Konsekuensinya: **setiap** query listing/baca yang sudah ada harus diaudit ulang dan ditambah filter `deleted_at IS NULL` — ini bukan pekerjaan sekali tempel lalu lupa, karena lupa satu tempat berarti data yang "sudah dihapus" tetap muncul di suatu laporan.

---

## 4. Yang Perlu Dipelajari — Domain Koperasi

- **Audit & kepatuhan**: koperasi wajib bisa menunjukkan siapa mengubah status keanggotaan, kapan, dan atas dasar apa — bagian dari kewajiban laporan keuangan tahunan dan RAT (Rapat Anggota Tahunan). Approval/reject anggota adalah kandidat pertama yang wajib tercatat, karena itu keputusan yang mengubah status keanggotaan resmi seseorang.
- **Struktur peran organisasi sesungguhnya**: Bendahara menyetujui transaksi, Sekretaris mengelola data anggota, Ketua/Pengurus akses penuh. Satu peran "admin" polos di Fase 1.5 memang sengaja disederhanakan untuk prototype; bagian ini adalah tempat perbedaan kewenangan itu mulai direpresentasikan sungguhan di sistem (meski seed data awal baru berisi `SUPERADMIN` dan `ANGGOTA` — role granular lain tinggal `INSERT` data kapan pengurus memintanya).

---

## 5. Langkah Kerja — Detail & Implementasi

### Langkah 1 — Lanjutkan folder yang sama

Lanjutkan folder `koperasi-prototype` (boleh rename ke `koperasi-full`). **Jangan buat project baru.** Pastikan Fase 1.5 sudah selesai secara struktur dan diuji — endpoint, model, dan layering-nya sudah berjalan, meskipun tabel `admins`/`members` masih kosong.

**Checklist sebelum mulai:**
- [ ] `git status` bersih, dan kondisi Fase 1.5 sudah di-commit sebagai titik aman (lihat bagian 8).
- [ ] Jalankan `SELECT COUNT(*) FROM admins;` dan `SELECT COUNT(*) FROM members;`; keduanya wajib menghasilkan `0`.
- [ ] Pastikan environment yang diperiksa adalah database target yang benar (development/staging), bukan database lain.
- [ ] Jika salah satu hasil bukan `0`, **jangan lanjutkan** migration penghapusan pada Langkah 3. Buat rencana migrasi data terpisah dan lakukan backup terlebih dahulu.
- [ ] Endpoint login Fase 1.5 bisa dipanggil tanpa error (meski belum ada akun untuk dicoba login, strukturnya harus tetap jalan).

---

### Langkah 2 — Desain skema RBAC (model + migration)

```python
# app/models/user.py
from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.sql import func
from app.core.database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(50), unique=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
```

```python
# app/models/role.py
from sqlalchemy import Column, Integer, String, ForeignKey, Table
from app.core.database import Base

# Tabel pivot many-to-many ditulis pakai Table() polos (bukan class),
# karena tidak butuh kolom tambahan di luar dua foreign key-nya.
user_roles = Table(
    "user_roles", Base.metadata,
    Column("user_id", Integer, ForeignKey("users.id"), primary_key=True),
    Column("role_id", Integer, ForeignKey("roles.id"), primary_key=True),
)

role_permissions = Table(
    "role_permissions", Base.metadata,
    Column("role_id", Integer, ForeignKey("roles.id"), primary_key=True),
    Column("permission_id", Integer, ForeignKey("permissions.id"), primary_key=True),
)

class Role(Base):
    __tablename__ = "roles"
    id = Column(Integer, primary_key=True)
    code = Column(String(30), unique=True, nullable=False)   # SUPERADMIN / ANGGOTA
    name = Column(String(100), nullable=False)

class Permission(Base):
    __tablename__ = "permissions"
    id = Column(Integer, primary_key=True)
    code = Column(String(50), unique=True, nullable=False)   # mis. members.approve
    name = Column(String(100), nullable=False)
```

**Catatan desain:** kolom `code` (bukan `id` mentah) yang dipakai di seluruh kode aplikasi untuk merujuk role/permission (`"members.approve"`, `"SUPERADMIN"`). Ini penting untuk *maintainability*: `id` hasil `bulk_insert` bisa berbeda antar environment (dev/staging/prod) kalau urutan insert pernah berubah, tapi `code` yang bersifat string tetap stabil dan terbaca di kode review tanpa perlu buka database.

**Migration pembuatan tabel + seed data awal** (role/permission adalah baris data, jadi seed-nya lewat `op.bulk_insert`, bukan didefinisikan sebagai `Enum` di kode):

```python
# alembic/versions/xxxx_create_rbac_tables.py
import sqlalchemy as sa
from alembic import op

def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(50), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("code", sa.String(30), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
    )
    op.create_table(
        "permissions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("code", sa.String(50), nullable=False, unique=True),
        sa.Column("name", sa.String(100), nullable=False),
    )
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("role_id", sa.Integer, sa.ForeignKey("roles.id"), primary_key=True),
    )
    op.create_table(
        "role_permissions",
        sa.Column("role_id", sa.Integer, sa.ForeignKey("roles.id"), primary_key=True),
        sa.Column("permission_id", sa.Integer, sa.ForeignKey("permissions.id"), primary_key=True),
    )

    roles_table = sa.table("roles", sa.column("id", sa.Integer), sa.column("code", sa.String), sa.column("name", sa.String))
    op.bulk_insert(roles_table, [
        {"id": 1, "code": "SUPERADMIN", "name": "Superadmin"},
        {"id": 2, "code": "ANGGOTA", "name": "Anggota"},
    ])

    permissions_table = sa.table(
        "permissions", sa.column("id", sa.Integer), sa.column("code", sa.String), sa.column("name", sa.String)
    )
    op.bulk_insert(permissions_table, [
        {"id": 1, "code": "members.view_pending", "name": "Melihat anggota berstatus pending"},
        {"id": 2, "code": "members.approve", "name": "Menyetujui pendaftaran anggota"},
        {"id": 3, "code": "members.reject", "name": "Menolak pendaftaran anggota"},
    ])

    role_permissions_table = sa.table(
        "role_permissions", sa.column("role_id", sa.Integer), sa.column("permission_id", sa.Integer)
    )
    op.bulk_insert(role_permissions_table, [
        {"role_id": 1, "permission_id": 1},  # SUPERADMIN dapat ketiga permission
        {"role_id": 1, "permission_id": 2},
        {"role_id": 1, "permission_id": 3},
    ])


def downgrade() -> None:
    op.drop_table("role_permissions")
    op.drop_table("user_roles")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("users")
```

> **Jebakan umum saat menyalin kode ini:** kalau file ini dibuat lewat `alembic revision -m "create rbac tables"`, Alembic sudah otomatis menyediakan stub `def upgrade():` dan `def downgrade():` kosong. **Isi ke dalam stub yang sudah ada**, jangan tambahkan `def upgrade():` baru di atasnya. Kalau sampai ada dua `def upgrade()` di file yang sama, Python memakai definisi yang paling akhir, dan definisi pertama (berisi semua `op.create_table`) akan diam-diam **tidak pernah dijalankan — tanpa error sama sekali**. Ini salah satu bug paling menjebak di Alembic karena tidak ada pesan error yang menunjukkan ke mana harus mencari.

Jalankan:

```bash
alembic upgrade head
```

Jangan hardcode role/permission di kode Python — keduanya baris data, bisa ditambah lewat `INSERT` biasa tanpa migration baru kalau nanti ada role tambahan (misal `BENDAHARA`, `SEKRETARIS`).

---

### Langkah 3 — Hubungkan `members` ke `users`, hapus skema autentikasi lama, lalu bootstrap SUPERADMIN pertama

Karena `admins` dan `members` masih **kosong (0 baris masing-masing)**, tidak ada baris akun yang dipindahkan atau dikonversi. Jalankan migration untuk mengubah struktur terlebih dahulu. Setelah migration selesai dan diverifikasi, jalankan script bootstrap secara manual untuk membuat SUPERADMIN pertama. Jangan mencampur kedua tanggung jawab ini: Alembic mengelola skema; script bootstrap membuat akun operasional pertama.

**Satu migration skema** — tambah kolom penghubung, buang kolom auth lama di `members`, dan buang tabel `admins`. Karena tabel `members` dipastikan kosong, `user_id` dapat langsung `nullable=False`. Migration ini tidak melakukan `INSERT` ke `users` atau `members` dan tidak membuat akun apa pun:

```python
# alembic/versions/xxxx_link_members_to_users_and_drop_admin_schema.py
import sqlalchemy as sa
from alembic import op

def upgrade():
    # members belum punya baris, jadi aman menambah FK wajib langsung dalam satu langkah
    op.add_column(
        "members",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
    )
    op.drop_column("members", "hashed_password")
    op.drop_table("admins")

def downgrade() -> None:
    op.add_column("members", sa.Column("hashed_password", sa.String(255), nullable=True))
    op.drop_column("members", "user_id")
    op.create_table(
        "admins",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(50), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
```

> **Kalau nanti kondisinya berubah** — misalnya migration ini baru dijalankan setelah aplikasi sempat dipakai dan tabel `admins`/`members` sudah terisi — jangan pakai migration di atas apa adanya. `op.add_column(..., nullable=False)` pada tabel yang sudah ada isinya akan gagal (Postgres tidak tahu harus mengisi apa untuk baris lama), dan `op.drop_table("admins")` akan membuang akun admin yang masih dipakai. Di kondisi itu, ikuti alur dua tahap (kolom nullable dulu → jalankan script migrasi data per baris → verifikasi jumlah baris cocok → baru migration pembersihan yang men-set `NOT NULL` dan drop tabel lama) seperti yang dijelaskan di dokumen **Fase 2 Full**.

Jalankan:

```bash
alembic upgrade head
```

**Bootstrap akun SUPERADMIN pertama (proses manual dan eksplisit).** Sampai tahap ini, migration belum membuat akun pengguna. Karena tidak ada akun `admins` lama yang bisa dipindahkan, `scripts/seed_superadmin.py` menjadi cara bootstrap untuk membuat akun pertama yang dapat login ke sistem RBAC. Script ini harus aman dijalankan: validasi role tersedia, cegah username duplikat, minta password secara interaktif, dan rollback jika terjadi error:

```python
# scripts/seed_superadmin.py
import os
import sys
from getpass import getpass

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.user import User
from app.models.role import Role, user_roles


def main() -> None:
    db = SessionLocal()
    try:
        # Bootstrap hanya boleh membuat akun pertama; jangan membuat duplikat.
        existing = db.query(User).filter(User.username == "admin").first()
        if existing:
            raise RuntimeError("Username 'admin' sudah digunakan; bootstrap dibatalkan.")

        role = db.query(Role).filter(Role.code == "SUPERADMIN").first()
        if role is None:
            raise RuntimeError("Role SUPERADMIN tidak ditemukan. Jalankan migration RBAC terlebih dahulu.")

        password = getpass("Password SUPERADMIN: ")
        confirmation = getpass("Ulangi password: ")
        if len(password) < 12:
            raise ValueError("Password minimal 12 karakter.")
        if password != confirmation:
            raise ValueError("Konfirmasi password tidak cocok.")

        user = User(username="admin", hashed_password=hash_password(password))
        db.add(user)
        db.flush()
        db.execute(user_roles.insert().values(user_id=user.id, role_id=role.id))
        db.commit()
        print(f"SUPERADMIN berhasil dibuat dengan user_id: {user.id}")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
```

Jalankan:

```bash
python scripts/seed_superadmin.py
```

Script di atas hanya membuat akun pada tabel `users` dan relasi pada `user_roles`. Script **tidak** membuat baris di tabel `members`. Dengan demikian, setelah bootstrap: terdapat satu user SUPERADMIN, sedangkan tabel `members` tetap kosong sampai pendaftaran anggota pertama dilakukan. Jika nama akun bootstrap ingin berbeda dari `admin`, ubah username melalui konfigurasi/argumen yang tervalidasi; jangan menerima password default yang disimpan di source code.

> **Catatan keamanan:** `"ganti_ini"` di atas adalah placeholder, bukan contoh yang boleh dipakai apa adanya. Jangan commit password sungguhan ke Git. Untuk pemakaian nyata, minta input lewat `getpass` (supaya tidak kelihatan di history terminal) atau baca dari environment variable yang tidak ikut ter-commit.

**Verifikasi sebelum lanjut**: coba login dengan akun ini lewat endpoint Langkah 4, pastikan token yang didapat bisa lolos `require_permission("members.view_pending")` (karena SUPERADMIN diberi ketiga permission lewat seed data di Langkah 2).

**File yang resmi pensiun di langkah ini** (hapus file-nya): `app/repositories/admin_repository.py`, `app/services/admin_service.py`, `app/routers/admin.py`, `scripts/create_admin.py`.

---

### Langkah 4 — Satukan login, ganti dependency otorisasi

```python
# app/schemas/auth.py — diubah, AdminLoginRequest dihapus, satu LoginRequest untuk semua
from pydantic import BaseModel

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
```

```python
# app/repositories/user_repository.py
from sqlalchemy.orm import Session
from app.models.user import User

def get_by_username(db: Session, username: str) -> User | None:
    return db.query(User).filter(User.username == username).first()
```

```python
# app/services/auth_service.py
from sqlalchemy.orm import Session
from app.core.security import verify_password
from app.models.user import User
from app.repositories import user_repository

def authenticate_user(db: Session, username: str, password: str) -> User:
    user = user_repository.get_by_username(db, username)
    if not user or not verify_password(password, user.hashed_password):
        raise ValueError("Username atau password salah")
    return user
```

> **Catatan keamanan:** pesan error sengaja sama ("Username atau password salah") baik untuk username yang tidak ada maupun password yang salah. Ini bukan kebetulan — membedakan dua pesan ("username tidak ditemukan" vs "password salah") membocorkan informasi ke penyerang tentang username mana saja yang valid (*user enumeration*). Pertahankan pola ini.

```python
# app/routers/auth.py — diubah total, satu endpoint untuk semua user
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import create_access_token
from app.schemas.auth import LoginRequest, LoginResponse
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/login", response_model=LoginResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    try:
        user = auth_service.authenticate_user(db, data.username, data.password)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e))
    token = create_access_token(subject=str(user.id))
    return LoginResponse(access_token=token)
```

Perhatikan `create_access_token(subject=str(user.id))` — cuma `id` polos, **tidak ada lagi** prefix `"admin:"` seperti trik Fase 1.5, karena wewenang sekarang dicek dari tabel, bukan dari isi token.

**Penting: pembuatan anggota bukan bagian dari bootstrap SUPERADMIN.** Karena tabel `members` dimulai kosong, baris anggota pertama hanya dibuat melalui alur pendaftaran. Pada implementasi pendaftaran, buat `User` dan `Member` dalam **satu transaksi database**: buat user beserta password hash, `flush()` untuk memperoleh `user.id`, buat `Member(user_id=user.id, status=MemberStatus.PENDING, ...)`, hubungkan role `ANGGOTA` melalui `user_roles`, lalu `commit()` sekali di akhir. Jika salah satu langkah gagal, lakukan rollback agar tidak tertinggal user tanpa profil anggota atau profil anggota tanpa identitas login. Pastikan role `ANGGOTA` sudah tersedia dari seed referensi RBAC. Jangan membuat data anggota contoh secara otomatis di migration atau startup aplikasi.

**Implementasi service `register_member`:** buat `User`, `Member`, dan assignment role dalam satu transaksi. Contoh berikut menunjukkan urutan dan tanggung jawabnya; sesuaikan nama field profil dengan `Member` yang sudah ada.

```python
# app/services/member_service.py
from app.models.enums import MemberStatus
from app.models.member import Member
from app.models.role import Role, user_roles
from app.models.user import User
from app.core.security import hash_password, verify_password

def register_member(db: Session, data: MemberCreate) -> Member:
    if member_repository.get_by_identity_number(db, data.identity_number):
        raise ValueError("Nomor identitas sudah terdaftar")

    username = getattr(data, "username", None) or data.identity_number
    if db.query(User).filter(User.username == username).first():
        raise ValueError("Username sudah terdaftar")

    user = User(
        username=username,
        hashed_password=hash_password(data.password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    role_anggota = db.query(Role).filter(Role.code == "ANGGOTA").first()
    if role_anggota is not None:
        db.execute(
            user_roles.insert().values(user_id=user.id, role_id=role_anggota.id)
        )

    member = Member(
        user_id=user.id,
        full_name=data.full_name,
        identity_number=data.identity_number,
        status=MemberStatus.PENDING,
    )
    return member_repository.create(db, member)
```

**Dependency otorisasi baru — `require_permission`, menggantikan `get_current_admin_id`:**

```python
# app/core/security.py — tambahan (HTTPBearer dari Fase 1.5 TETAP dipakai, tidak diganti)
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models.user import User
from app.models.role import Permission
from app.models.role import user_roles, role_permissions

bearer_scheme = HTTPBearer()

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

`require_permission("members.approve")` dipanggil **per-endpoint** (bukan sekali untuk semua) — ini yang membuatnya disebut "granular": endpoint berbeda bisa butuh permission berbeda, dicek lewat satu dependency generik yang sama.

> **Catatan performa (opsional, bukan blocker):** query `has_permission` di atas melakukan join empat tabel setiap kali endpoint terproteksi dipanggil. Untuk skala satu koperasi kecil ini bukan masalah. Kalau nanti trafiknya naik signifikan, opsi lanjutannya adalah menyimpan daftar permission di dalam JWT payload saat login (lalu di-refresh saat role berubah) — tapi itu trade-off baru (token jadi lebih besar, dan perubahan role tidak langsung berlaku sampai re-login). **Jangan optimasi ini sekarang** — baru relevan kalau sudah terukur jadi bottleneck nyata (YAGNI).

**Endpoint approval pindah dari `routers/admin.py` ke `routers/members.py`:**

```python
# app/routers/members.py — tambahan (admin.py dihapus)
from app.core.security import require_permission
from app.schemas.member import MemberOut
from app.services import member_service

@router.get("/pending", response_model=list[MemberOut])
def list_pending(db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.view_pending"))):
    return member_service.list_pending_members(db)

@router.post("/{member_id}/approve", response_model=MemberOut)
def approve(member_id: int, db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.approve"))):
    try:
        return member_service.approve_member(db, member_id, actor_user_id=user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.post("/{member_id}/reject", response_model=MemberOut)
def reject(member_id: int, db: Session = Depends(get_db), user_id: int = Depends(require_permission("members.reject"))):
    try:
        return member_service.reject_member(db, member_id, actor_user_id=user_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
```

`actor_user_id` di sini bukan dekorasi — dipakai di Langkah 6 untuk mencatat **siapa** yang melakukan approve/reject ke `audit_logs`.

---

### Langkah 5 — Formalkan `Member.status` jadi `ENUM`

```python
# app/models/enums.py — tambahan
class MemberStatus(str, enum.Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    REJECTED = "REJECTED"
```

**Cek data lama dulu, SEBELUM migration** (pola sama seperti `savings_type` di Fase 1.5) — ini langkah yang paling sering dilewatkan dan paling berbahaya kalau dilewatkan:

```sql
SELECT DISTINCT status FROM members;
```

Kalau hasilnya ada nilai di luar `PENDING`/`ACTIVE`/`REJECTED` (misalnya typo `"pending"` huruf kecil, atau `NULL`), migration `ALTER COLUMN ... USING status::member_status_enum` di bawah akan **gagal di tengah jalan** — dan pada database yang sudah berisi data produksi, migration yang gagal separuh jalan jauh lebih merepotkan untuk dibersihkan daripada dicegah sejak awal.

```python
# alembic/versions/xxxx_convert_member_status_to_enum.py
def upgrade():
    member_status_enum = sa.Enum("PENDING", "ACTIVE", "REJECTED", name="member_status_enum")
    member_status_enum.create(op.get_bind(), checkfirst=True)
    op.execute(
        "ALTER TABLE members ALTER COLUMN status TYPE member_status_enum "
        "USING status::member_status_enum"
    )

def downgrade() -> None:
    op.execute(
        "ALTER TABLE members ALTER COLUMN status TYPE VARCHAR(20) USING status::text"
    )
    sa.Enum(name="member_status_enum").drop(op.get_bind(), checkfirst=True)
```

```python
# app/models/member.py — diubah: status pakai SQLEnum
from sqlalchemy import Enum as SQLEnum
from app.models.enums import MemberStatus

status = Column(SQLEnum(MemberStatus, name="member_status_enum"), nullable=False, default=MemberStatus.PENDING)
```

**Penyelarasan model `Member` dengan RBAC:** model anggota tidak lagi menyimpan kredensial. Tambahkan relasi wajib ke `users`; pertahankan kolom profil anggota lain yang sudah ada di proyek.

```python
# app/models/member.py — perubahan kolom
class Member(Base):
    __tablename__ = "members"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, unique=True)
    member_number = Column(String(20), unique=True, nullable=True)
    full_name = Column(String(100), nullable=False)
# Pertahankan: kolom profil anggota, status, member_number, deleted_at, dan lainnya.
```

Relasi `unique=True` memastikan satu akun `User` hanya memiliki satu profil `Member`. Pastikan migration dan model sama-sama menerapkan aturan ini.


---

### Langkah 6 — Tambahkan `audit_logs`

```python
# app/models/audit_log.py
from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, JSON
from sqlalchemy.sql import func
from app.core.database import Base

class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    action = Column(String(50), nullable=False)
    entity = Column(String(50), nullable=False)
    entity_id = Column(Integer, nullable=False)
    old_value = Column(JSON, nullable=True)
    new_value = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
```

**Migration pembuatan tabel** (contoh — sesuaikan nama file hasil `alembic revision`):

```python
# alembic/versions/xxxx_create_audit_logs_table.py
def upgrade():
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("entity", sa.String(50), nullable=False),
        sa.Column("entity_id", sa.Integer, nullable=False),
        sa.Column("old_value", sa.JSON, nullable=True),
        sa.Column("new_value", sa.JSON, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    # Index komposit: query audit log hampir selalu difilter per entity + entity_id
    # ("tampilkan riwayat perubahan anggota #42"), jadi index ini jauh lebih
    # berguna daripada index tunggal di masing-masing kolom.
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity", "entity_id"])

def downgrade() -> None:
    op.drop_index("ix_audit_logs_entity", table_name="audit_logs")
    op.drop_table("audit_logs")
```

```python
# app/repositories/audit_log_repository.py
from sqlalchemy.orm import Session
from app.models.audit_log import AuditLog

def create(db: Session, user_id: int, action: str, entity: str, entity_id: int, old_value: dict = None, new_value: dict = None) -> AuditLog:
    log = AuditLog(user_id=user_id, action=action, entity=entity, entity_id=entity_id, old_value=old_value, new_value=new_value)
    db.add(log)
    return log
```

Perhatikan `audit_log_repository.create` **tidak** memanggil `db.commit()` sendiri — ia hanya `db.add()`. Ini disengaja: pencatatan log dan perubahan status anggota harus jadi **satu transaksi atomik**. Kalau `create()` commit sendiri lalu baris berikutnya di service gagal, kamu bisa berakhir dengan log yang tercatat tapi perubahan data yang tidak jadi (atau sebaliknya) — audit log jadi tidak bisa dipercaya, padahal itu seluruh alasan ia dibuat.

```python
# app/services/member_service.py — approve_member diubah, dicatat ke audit_logs
from app.repositories import audit_log_repository

def approve_member(db: Session, member_id: int, actor_user_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if not member:
        raise ValueError("Anggota tidak ditemukan")
    if member.status != MemberStatus.PENDING:
        raise ValueError("Anggota ini sudah diproses sebelumnya")

    old_status = member.status
    member.member_number = generate_member_number(db)
    member.status = MemberStatus.ACTIVE
    db.flush()

    audit_log_repository.create(
        db, user_id=actor_user_id, action="APPROVE", entity="member", entity_id=member.id,
        old_value={"status": old_status.value},
        new_value={"status": member.status.value, "member_number": member.member_number},
    )
    db.commit()
    db.refresh(member)
    return member
```

`reject_member` menggunakan pola audit yang sama, dengan `actor_user_id` wajib dan validasi status awal:

```python
# app/services/member_service.py
def reject_member(db: Session, member_id: int, actor_user_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if member is None or member.deleted_at is not None:
        raise ValueError("Anggota tidak ditemukan")
    if member.status != MemberStatus.PENDING:
        raise ValueError("Anggota ini sudah diproses sebelumnya")

    old_status = member.status
    try:
        member.status = MemberStatus.REJECTED
        db.flush()
        audit_log_repository.create(
            db, user_id=actor_user_id, action="REJECT",
            entity="member", entity_id=member.id,
            old_value={"status": old_status.value},
            new_value={"status": member.status.value},
        )
        db.commit()
        db.refresh(member)
        return member
    except Exception:
        db.rollback()
        raise
```

Audit log dan perubahan status berada dalam satu transaksi. Jika salah satunya gagal, keduanya di-rollback.

---

### Langkah 7 — Perbaiki `generate_member_number` dengan row locking

```python
# app/models/counter.py — tabel kecil khusus penomoran
from sqlalchemy import Column, Integer
from app.core.database import Base

class MemberNumberCounter(Base):
    __tablename__ = "member_number_counters"
    year = Column(Integer, primary_key=True)
    last_number = Column(Integer, nullable=False, default=0)
```

```python
# alembic/versions/xxxx_create_member_number_counters_table.py
def upgrade():
    op.create_table(
        "member_number_counters",
        sa.Column("year", sa.Integer, primary_key=True),
        sa.Column("last_number", sa.Integer, nullable=False, server_default="0"),
    )

def downgrade() -> None:
    op.drop_table("member_number_counters")
```

```python
# app/services/member_service.py — generate_member_number diubah
from sqlalchemy import select
from app.models.counter import MemberNumberCounter

def generate_member_number(db: Session) -> str:
    year = datetime.utcnow().year
    counter = db.execute(
        select(MemberNumberCounter).where(MemberNumberCounter.year == year).with_for_update()
    ).scalar_one_or_none()
    if counter is None:
        counter = MemberNumberCounter(year=year, last_number=0)
        db.add(counter)
        db.flush()
    counter.last_number += 1
    return f"UB{year}-{counter.last_number:03d}"
```

**Kenapa ini memperbaiki race condition:** `.with_for_update()` mengunci baris counter tahun berjalan di level database. Kalau dua request `approve` datang nyaris bersamaan, transaksi kedua akan **menunggu** sampai transaksi pertama selesai (commit atau rollback) — bukan ikut membaca `last_number` yang sama lalu sama-sama menambah dari angka itu. Tanpa lock ini, skenario klasiknya: request A baca `last_number = 5`, request B juga baca `5` sebelum A sempat commit, keduanya menghasilkan nomor `UB2026-006` — dua anggota berbeda dengan nomor anggota kembar, yang untuk koperasi adalah masalah kepatuhan data, bukan sekadar bug kosmetik.

Satu hal yang perlu diingat: `generate_member_number` harus dipanggil **di dalam transaksi yang sama** dengan perubahan status member (lihat `approve_member` di Langkah 6 — tidak ada `db.commit()` di antara pemanggilan `generate_member_number` dan `db.commit()` di akhir). Kalau lock dilepas (commit) sebelum status member ikut tersimpan, manfaat lock-nya hilang.

Ini pengenalan konsep yang akan kamu pakai lebih intensif di ledger dua sisi pada Fase Advanced, di mana row locking menjaga konsistensi saldo antar transaksi konkuren.

---

### Langkah 8 — Tambahkan soft delete

```python
# app/models/member.py — tambahan kolom
deleted_at = Column(DateTime(timezone=True), nullable=True)
```

```python
# alembic/versions/xxxx_add_deleted_at_to_members.py
def upgrade():
    op.add_column("members", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True))

def downgrade() -> None:
    op.drop_column("members", "deleted_at")
```

Semua query `list`/`get` di `member_repository.py` ditambah filter `Member.deleted_at.is_(None)`. Terapkan juga pada pencarian berdasarkan identitas, termasuk fungsi `list_by_status` dan `get_by_identity_number`; jangan hanya memperbaiki `list_all`. Contoh:

```python
# app/repositories/member_repository.py — sebelum
def list_all(db: Session) -> list[Member]:
    return db.query(Member).all()

# sesudah
def list_all(db: Session) -> list[Member]:
    return db.query(Member).filter(Member.deleted_at.is_(None)).all()
```

"Hapus" anggota berarti:

```python
def soft_delete(db: Session, member: Member) -> None:
    member.deleted_at = func.now()
    db.commit()
```

**Bukan** `db.delete(member)` / `DELETE FROM members`.

Contoh filter repository yang wajib dipertahankan:

```python
# app/repositories/member_repository.py
def list_by_status(db: Session, status: MemberStatus) -> list[Member]:
    return (
        db.query(Member)
        .filter(Member.status == status, Member.deleted_at.is_(None))
        .all()
    )

def get_by_identity_number(db: Session, identity_number: str) -> Member | None:
    return (
        db.query(Member)
        .filter(
            Member.identity_number == identity_number,
            Member.deleted_at.is_(None),
        )
        .first()
    )
```

Implementasikan soft delete di service agar perubahan dan audit log (bila aktor diberikan) dikelola konsisten:

```python
# app/services/member_service.py
def soft_delete_member(
    db: Session, member_id: int, actor_user_id: int | None = None
) -> None:
    member = member_repository.get_by_id(db, member_id)
    if member is None or member.deleted_at is not None:
        raise ValueError("Anggota tidak ditemukan")

    try:
        member.deleted_at = func.now()
        db.flush()
        if actor_user_id is not None:
            audit_log_repository.create(
                db, user_id=actor_user_id, action="SOFT_DELETE",
                entity="member", entity_id=member.id,
                old_value={"deleted_at": None},
                new_value={"deleted_at": "now"},
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
```

Karena `audit_logs.user_id` bersifat `nullable=False`, log hanya dibuat jika `actor_user_id` tersedia. Untuk endpoint yang dapat dipanggil pengguna, sebaiknya aktor diwajibkan dan diambil dari `require_permission`; parameter opsional hanya untuk pemanggilan internal yang memang tidak memiliki aktor.

> **Checklist wajib untuk langkah ini:** buat daftar eksplisit setiap fungsi di `member_repository.py` yang mengambil data (bukan cuma `list_all`, tapi juga `get_by_id`, pencarian berdasarkan nomor identitas untuk login, dsb.) dan tandai satu per satu mana yang sudah ditambah filter `deleted_at.is_(None)`. Query yang dipakai untuk **login** (`get_by_username` di `user_repository.py`, atau lookup member untuk cek status) juga perlu dipikirkan: apakah anggota yang sudah "dihapus" boleh masih login? Kemungkinan besar tidak — pertimbangkan filter yang sama di jalur autentikasi, bukan cuma di listing.

---

### Langkah 9 — Test & Docker (dirujuk ke dokumen terpisah)

- **Testing (pytest)**: lihat dokumen **Fase 2.2: Testing**. Minimal satu test untuk setiap service yang mengubah data uang ATAU status keanggotaan — untuk bagian RBAC ini berarti minimal: `approve_member`, `reject_member`, dan `require_permission` (kasus punya izin / tidak punya izin / token tidak valid).
- **Docker untuk test**: lihat dokumen **Fase 2.1: Docker (PostgreSQL untuk Test)**. PostgreSQL lokal via Docker Compose dipakai **khusus** untuk integration test — bukan pengganti Supabase, dan test integrasi **tidak boleh** dijalankan ke project Supabase yang sudah berisi data sungguhan dari Fase 1/1.5.

---

## 6. Struktur Folder Terkait (RBAC & Keanggotaan)

```
koperasi-full/  (lanjutan dari koperasi-prototype/)
├── scripts/
│   ├── create_admin.py          # ❌ pensiun, lihat Langkah 3
│   └── seed_superadmin.py       # 🆕 bootstrap SUPERADMIN pertama
├── app/
│   ├── main.py                  # diubah: daftar ulang routers (admin.py tidak ada lagi)
│   ├── core/
│   │   ├── security.py          # diubah: get_current_admin_id → require_permission(code)
│   │   └── exceptions.py        # 🆕 exception class + handler terpusat
│   ├── models/
│   │   ├── admin.py             # ❌ pensiun setelah migrasi data Langkah 3 selesai
│   │   ├── enums.py             # diubah: + MemberStatus baru
│   │   ├── member.py            # diubah: + user_id FK, status jadi ENUM, + deleted_at,
│   │   │                        #          hashed_password dihapus
│   │   ├── user.py              # 🆕
│   │   ├── role.py              # 🆕 (roles, permissions, user_roles, role_permissions)
│   │   ├── audit_log.py         # 🆕
│   │   └── counter.py           # 🆕 (member_number_counters)
│   ├── schemas/
│   │   └── auth.py              # diubah: AdminLoginRequest dihapus, satu LoginRequest untuk semua
│   ├── repositories/
│   │   ├── admin_repository.py  # ❌ pensiun
│   │   ├── user_repository.py   # 🆕
│   │   ├── audit_log_repository.py  # 🆕
│   │   └── member_repository.py # diubah: semua query listing + filter deleted_at.is_(None)
│   ├── services/
│   │   ├── admin_service.py     # ❌ pensiun
│   │   ├── auth_service.py      # 🆕 (menggantikan logic login admin & member yang terpisah)
│   │   └── member_service.py    # diubah: approve/reject catat audit log, penomoran pakai locking,
│   │                            #          soft delete
│   └── routers/
│       ├── admin.py             # ❌ pensiun, endpoint approve/reject pindah ke members.py
│       └── members.py           # diubah: + endpoint pending/approve/reject dari admin.py
├── alembic/
│   └── versions/                # migration baru: rbac tables, user_id di members,
│                                 #                  cleanup admins, member_status enum,
│                                 #                  audit_logs, member_number_counters,
│                                 #                  deleted_at di members
├── tests/                       # 🆕
│   ├── unit/
│   └── integration/
└── README.md
```

> Catatan: file terkait Simpanan & Ledger (`app/models/ledger.py`, perubahan `savings_service.py`, dll.) **tidak** ditampilkan di sini karena itu cakupan Fase 2 Bagian B. Lihat dokumen Fase 2 Full untuk gambaran gabungan seluruh fase.

---

## 7. Rancangan Sistem (Tabel Inti)

Tabel yang relevan dengan bagian ini pada akhir pengerjaan:

| Tabel | Peran |
|---|---|
| `users` | Identitas login tunggal. Kosong sebelum bootstrap; setelah bootstrap berisi SUPERADMIN pertama, lalu bertambah melalui pendaftaran user. |
| `roles` | Baris data peran organisasi (`SUPERADMIN`, `ANGGOTA`, dan role granular lain yang bisa ditambah kapan saja). |
| `permissions` | Baris data hak akses granular (`members.view_pending`, `members.approve`, `members.reject`, dst). |
| `user_roles` | Tabel pivot user ↔ role. |
| `role_permissions` | Tabel pivot role ↔ permission. |
| `members` | Kosong pada kondisi awal dan tetap kosong setelah bootstrap SUPERADMIN. Baris baru dibuat hanya saat pendaftaran anggota; memiliki `user_id` (FK ke `users`), `status` (`ENUM`), dan `deleted_at`. Kolom `hashed_password` lama dihapus. |
| `member_number_counters` | Counter penomoran anggota per tahun, dikunci lewat `SELECT ... FOR UPDATE` saat approval. |
| `audit_logs` | Catatan siapa/kapan/apa untuk setiap aksi sensitif — dimulai dari approve/reject anggota. |

Belum ada di bagian ini (sengaja ditunda): `savings_types`, `savings_accounts`, `ledger_entries` (Bagian B); ledger dua sisi penuh, pinjaman, SHU terhitung otomatis, dual-approval, refresh token rotation, 2FA (Fase Advanced).

---

## 8. Catatan Tambahan & Checklist Mentor

- **Commit kondisi Fase 1.5 yang sudah teruji sebagai titik aman**, sebelum mulai migrasi RBAC di bagian ini. Titik aman yang benar adalah kondisi **setelah** approval flow dan enum Fase 1.5 selesai dan teruji — bukan sebelum itu, karena rollback ke titik yang lebih awal berarti kehilangan pekerjaan Fase 1.5 juga.
- Bagian ini sengaja "membongkar" beberapa hal yang baru dibangun di Fase 1.5 (tabel `admins` terpisah, trik prefix token `"admin:"`). Ini **konsekuensi sadar** dari keputusan menunda RBAC sesungguhnya sampai fase ini, bukan kerja sia-sia atau tanda ada yang salah di Fase 1.5 — prototype memang seharusnya memakai solusi paling sederhana yang cukup untuk saat itu (KISS), lalu diganti begitu kebutuhannya berkembang.
- **Urutan perubahan penting dan tidak bisa diacak**: (1) verifikasi `admins` dan `members` sama-sama kosong, (2) buat skema RBAC beserta data referensi role/permission, (3) hubungkan `members` ke `users` dan hapus skema autentikasi lama, (4) jalankan bootstrap SUPERADMIN secara manual, lalu (5) verifikasi login dan permission. Karena tidak ada data akun lama, tidak ada tahap pemindahan data; verifikasi yang wajib adalah memastikan prasyarat kosong benar dan migration berjalan pada database yang tepat.
- **Jangan lupa kebalikan dari migrasi data**: setiap migration Alembic yang menghapus data (`op.drop_column`, `op.drop_table`) menulis `downgrade()` yang jujur bahwa ia hanya mengembalikan struktur tabel, **bukan** datanya. Kalau rollback data sungguhan dibutuhkan, itu urusan backup/restore database, bukan `alembic downgrade`.
- Mulai tulis minimal satu test untuk `approve_member`, `reject_member`, dan `require_permission` — ini bagian paling berisiko kalau salah (mengubah status resmi keanggotaan seseorang) dan paling mudah diverifikasi otomatis.
- Setup CI dasar (GitHub Actions) yang menjalankan `pytest` setiap push mulai relevan di bagian ini, bukan ditunda sampai semua fitur selesai.
- Belum dibahas di sini, sengaja ditunda ke Fase Advanced: dual-approval, refresh token rotation, 2FA.
- Lihat juga dokumen terkait: **Fase 2.1** (Docker untuk test), **Fase 2.2** (Testing), dan **Fase 2 Bagian B** (Simpanan & Ledger) untuk cakupan lain dari Fase 2 secara penuh.

## Note:

```
# app/services/member_service.py
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.core.security import hash_password, verify_password
from app.models.counter import MemberNumberCounter
from app.models.enums import MemberStatus
from app.models.member import Member
from app.models.role import Role, user_roles
from app.models.user import User
from app.repositories import audit_log_repository, member_repository
from app.schemas.member import MemberCreate

def register_member(db: Session, data: MemberCreate) -> Member:
    if member_repository.get_by_identity_number(db, data.identity_number):
        raise ValueError("Nomor identitas sudah terdaftar")

    username = getattr(data, "username", None) or data.identity_number
    if db.query(User).filter(User.username == username).first():
        raise ValueError("Username sudah terdaftar")

    user = User(
        username=username,
        hashed_password=hash_password(data.password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    role_anggota = db.query(Role).filter(Role.code == "ANGGOTA").first()
    if role_anggota is not None:
        db.execute(
            user_roles.insert().values(user_id=user.id, role_id=role_anggota.id)
        )

    member = Member(
        user_id=user.id,
        full_name=data.full_name,
        identity_number=data.identity_number,
        status=MemberStatus.PENDING,
    )
    return member_repository.create(db, member)

def authenticate_member(db: Session, identity_number: str, password: str) -> Member:
    member = member_repository.get_by_identity_number(db, identity_number)
    user = getattr(member, "user", None) if member else None
    password_hash = getattr(user, "hashed_password", None) if user else None
    if not member or not password_hash or not verify_password(password, password_hash):
        raise ValueError("Nomor identitas atau password salah")
    return member

def list_pending_members(db: Session) -> list[Member]:
    return member_repository.list_by_status(db, "PENDING")

def generate_member_number(db: Session) -> str:
    year = datetime.utcnow().year
    counter = db.execute(
        select(MemberNumberCounter).where(MemberNumberCounter.year == year).with_for_update()
    ).scalar_one_or_none()
    if counter is None:
        counter = MemberNumberCounter(year=year, last_number=0)
        db.add(counter)
        db.flush()
    counter.last_number += 1
    return f"UB{year}-{counter.last_number:03d}"

def approve_member(db: Session, member_id: int, actor_user_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if not member:
        raise ValueError("Anggota tidak ditemukan")
    if member.status != MemberStatus.PENDING:
        raise ValueError("Anggota ini sudah diproses sebelumnya")

    old_status = member.status
    member.member_number = generate_member_number(db)
    member.status = MemberStatus.ACTIVE
    db.flush()

    audit_log_repository.create(
        db,
        user_id=actor_user_id,
        action="APPROVE",
        entity="member",
        entity_id=member.id,
        old_value={"status": old_status.value},
        new_value={"status": member.status.value, "member_number": member.member_number},
    )
    db.commit()
    db.refresh(member)
    return member

def reject_member(db: Session, member_id: int, actor_user_id: int) -> Member:
    member = member_repository.get_by_id(db, member_id)
    if member is None or member.deleted_at is not None:
        raise ValueError("Anggota tidak ditemukan")
    if member.status != MemberStatus.PENDING:
        raise ValueError("Anggota ini sudah diproses sebelumnya")

    old_status = member.status
    try:
        member.status = MemberStatus.REJECTED
        db.flush()
        audit_log_repository.create(
            db, user_id=actor_user_id, action="REJECT",
            entity="member", entity_id=member.id,
            old_value={"status": old_status.value},
            new_value={"status": member.status.value},
        )
        db.commit()
        db.refresh(member)
        return member
    except Exception:
        db.rollback()
        raise

def soft_delete_member(db: Session, member_id: int, actor_user_id: int | None = None) -> None:
    member = member_repository.get_by_id(db, member_id)
    if member is None or member.deleted_at is not None:
        raise ValueError("Anggota tidak ditemukan")

    try:
        member.deleted_at = func.now()
        db.flush()
        if actor_user_id is not None:
            audit_log_repository.create(
                db, user_id=actor_user_id, action="SOFT_DELETE",
                entity="member", entity_id=member.id,
                old_value={"deleted_at": None},
                new_value={"deleted_at": "now"},
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
```