# Roadmap Koperasi — Fase 5.2: Role Jabatan Kepengurusan, Pemberian Role, dan Test Matriks Permission

## Catatan Editorial

Fase 5.1 menghasilkan banyak permission baru, tetapi baru dua role yang punya isi: `SUPERADMIN` (semuanya, termasuk urusan harian) dan `ANGGOTA`. Itu cukup untuk uji coba, tidak untuk dipakai oleh kepengurusan sungguhan. Fase ini membuat role yang **mencerminkan struktur koperasi di lapangan**, cara memberikan role itu ke akun, dan test yang membuktikan pembagiannya benar.

Yang dikerjakan (backend saja, tanpa frontend):

1. **Migration seed role jabatan**: `SEKRETARIS`, `BENDAHARA`, `KETUA_PENGURUS`, `PENGAWAS`, beserta permission-nya.
2. **Pemberian dan pencabutan role**: service `role_service` (bisa dipakai ulang oleh endpoint di fase mendatang) dan script CLI `scripts/assign_role.py`, dengan audit log.
3. **Test matriks permission**: satu "tabel kesepakatan" di dalam test yang diperiksa terhadap database hasil migration **dan** terhadap perilaku endpoint sungguhan.

### Prinsip desain

- **Role = fungsi jabatan, bukan nama orang.** Dua Bendahara = dua akun dengan satu role `BENDAHARA`. Ketua Pengawas dan Anggota Pengawas = satu role `PENGAWAS`.
- **Satu orang boleh memegang beberapa role.** Skema `user_roles` sudah many-to-many sejak Fase 2A. Semua pengurus dan pengawas tetap memegang `ANGGOTA` sebagai role tambahan, karena mereka juga anggota (bisa mengajukan setoran sendiri).
- **Role adalah data, bukan kode** (aturan Fase 2 bagian 2). Karena itu role dibuat lewat migration seed, bukan `Enum`.
- **Penasehat dan Pengelola sembako belum diberi role.** Belum ada fitur sistem yang relevan untuk mereka (YAGNI). Kalau keduanya anggota, cukup `ANGGOTA`.

---

## 1. Matriks Role → Permission (kesepakatan)

Ini rancangan dari diskusi sebelumnya, ditambah dua keputusan terbaru darimu.

| Permission | `ANGGOTA` | `SEKRETARIS` | `BENDAHARA` | `KETUA_PENGURUS` | `PENGAWAS` |
| --- | :-: | :-: | :-: | :-: | :-: |
| `savings.view_own` | ✓ | | | | |
| `savings.deposit_own` | ✓ | | | | |
| `savings.withdraw_own` | ✓ | | | | |
| `members.view_pending` | | ✓ | | ✓ | ✓ |
| `members.view_all` | | ✓ | ✓ | ✓ | ✓ |
| `members.approve` | | ✓ | | ✓ | |
| `members.reject` | | ✓ | | ✓ | |
| `members.delete` | | ✓ | | ✓ | |
| `savings.deposit` (loket) | | | ✓ | **✓** | |
| `savings.withdraw` (loket) | | | ✓ | **✓** | |
| `savings.view_all` | | | ✓ | ✓ | ✓ |
| `savings.view_requests` | | | ✓ | **✓** | ✓ |
| `savings.approve` | | | ✓ | **✓** | |
| `savings.reject` | | | ✓ | **✓** | |
| `audit.view` | | | | ✓ | ✓ |

Cetak tebal = hasil keputusanmu pada diskusi ini.

### Tabel Role, Hak Akses, dan Tanggung Jawab

Matriks di atas menjawab "permission apa dimiliki role apa". Tabel di bawah menjawab pertanyaan yang biasanya diajukan pengurus: "siapa memegang role ini, apa yang boleh dilakukan, apa tanggung jawabnya, dan apa batasannya". Isinya harus tetap sama dengan matriks di atas dan dengan `EXPECTED` di test (bagian 8).

| Role | Jabatan yang memegang | Hak akses | Tanggung jawab | Batasan |
| --- | --- | --- | --- | --- |
| **ANGGOTA** | Semua anggota, termasuk pengurus dan pengawas (sebagai role tambahan) | Melihat saldo dan riwayat sendiri, mengajukan setoran dan penarikan atas rekening sendiri (`savings.view_own`, `savings.deposit_own`, `savings.withdraw_own`) | Mengajukan transaksi dengan benar, memantau saldo dan status pengajuannya | Tidak bisa menyebut anggota lain, tidak bisa mencatat transaksi langsung, tidak bisa menyetujui apa pun |
| **SEKRETARIS** | Sekretaris Pengurus (1 akun) | Melihat pendaftar dan seluruh anggota, menyetujui atau menolak pendaftaran, menghapus (soft delete) anggota (`members.view_pending`, `members.view_all`, `members.approve`, `members.reject`, `members.delete`) | Mengelola data keanggotaan: memverifikasi pendaftar, menjaga data tetap benar | Tidak menyentuh uang (setor, tarik, persetujuan pengajuan), tidak membaca audit log |
| **BENDAHARA** | Bendahara 1 dan Bendahara 2 (2 akun) | Melihat anggota, mencatat setor dan tarik di loket, melihat seluruh saldo, melihat, menyetujui, dan menolak pengajuan anggota (`members.view_all`, `savings.deposit`, `savings.withdraw`, `savings.view_all`, `savings.view_requests`, `savings.approve`, `savings.reject`) | Mengelola transaksi simpanan: memeriksa pengajuan anggota, mencatat transaksi tunai | Tidak mengelola keanggotaan (setujui, tolak, hapus), tidak membaca audit log, tidak boleh menyetujui pengajuannya sendiri |
| **KETUA_PENGURUS** | Ketua Pengurus (1 akun) | Melihat pendaftar dan anggota, menyetujui atau menolak pendaftaran (cadangan), menghapus (soft delete) anggota, mencatat setor dan tarik di loket, melihat saldo semua anggota, menyetujui atau menolak pengajuan, membaca audit log (`members.view_pending`, `members.view_all`, `members.approve`, `members.reject`, `members.delete`, `savings.deposit`, `savings.withdraw`, `savings.view_all`, `savings.view_requests`, `savings.approve`, `savings.reject`, `audit.view`) | Memimpin dan memantau seluruh operasional, menjadi cadangan Sekretaris dan Bendahara | Tidak boleh menyetujui pengajuannya sendiri |
| **PENGAWAS** | Ketua Pengawas dan anggota Pengawas (3 akun) | Hanya membaca: pendaftar, anggota, saldo semua anggota, antrean pengajuan, audit log (`members.view_pending`, `members.view_all`, `savings.view_all`, `savings.view_requests`, `audit.view`) | Mengawasi Pengurus: memeriksa transaksi dan jejak keputusan | Tidak boleh mengubah data apa pun |
| **SUPERADMIN** | Admin teknis | Semua hak operasional yang ada saat ini, ditambah pemberian role lewat script | Membuat akun awal, memberi dan mencabut role, menjaga sistem | Sebaiknya tidak dipakai untuk urusan harian (lihat bagian 9). Tidak boleh dicabut kalau tinggal satu pemegang |

Penasehat dan Pengelola unit usaha sembako belum punya role. Kalau mereka anggota, cukup `ANGGOTA`.

#### Arti tiap permission

| Permission | Artinya |
| --- | --- |
| `savings.view_own` | Melihat saldo dan riwayat milik sendiri |
| `savings.deposit_own`, `savings.withdraw_own` | Mengajukan setoran atau penarikan sendiri (menunggu persetujuan) |
| `members.view_pending` | Melihat daftar pendaftar yang menunggu |
| `members.view_all` | Melihat daftar dan profil semua anggota |
| `members.approve`, `members.reject` | Menyetujui atau menolak pendaftar |
| `members.delete` | Menghapus anggota (soft delete, data tetap tersimpan) |
| `savings.deposit`, `savings.withdraw` | Mencatat setoran atau penarikan langsung (di loket), tanpa pengajuan |
| `savings.view_all` | Melihat saldo dan riwayat anggota mana pun |
| `savings.view_requests` | Melihat antrean pengajuan transaksi |
| `savings.approve`, `savings.reject` | Menyetujui atau menolak pengajuan anggota |
| `audit.view` | Membaca audit log |

#### Aturan yang berlaku untuk semua role

- Satu orang boleh memegang beberapa role, dan haknya digabung.
- Pengaju tidak boleh menyetujui pengajuannya sendiri (maker-checker, Fase 5.1).
- Penarikan simpanan WAJIB ditolak, saldo tidak boleh minus, dan hanya anggota ACTIVE yang bisa bertransaksi.
- Semua keputusan dan transaksi tercatat di audit log beserta pelakunya, termasuk pemberian dan pencabutan role.

> **Pemeliharaan:** kalau pembagian wewenang berubah, perbarui tiga tempat sekaligus dalam satu commit: tabel di atas, `ROLES` di migration baru, dan `EXPECTED` di `test_role_matrix.py`. Dokumen, kode, dan test tidak memuat nama orang. Siapa memegang role apa hanya ada di database (`user_roles`) dan jejaknya di audit log, jadi pergantian pengurus cukup `revoke`/`assign` lewat script.

### Asumsi yang perlu dikonfirmasi

1. ~~`members.delete` dipindah dari Ketua ke Sekretaris~~ **Sudah dikonfirmasi: Ketua tetap memegang `members.delete`, dan Sekretaris juga memegangnya.** Jadi penghapusan anggota bisa dilakukan oleh dua role. Semua jejaknya tetap tercatat di audit log (`SOFT_DELETE`, lengkap dengan pelakunya).
2. **`SUPERADMIN` tidak diubah di fase ini** (lihat bagian 9). Ini yang masih perlu kamu konfirmasi.

> **Catatan sudut pandang pengendalian internal (bukan keberatan):** Ketua sekarang bisa mencatat setoran/penarikan loket langsung (`savings.deposit`/`withdraw`) dan juga menyetujui pengajuan anggota. Aturan "pengaju tidak boleh menyetujui pengajuannya sendiri" (Fase 5.1) tetap melindungi kasus Ketua mengajukan lalu menyetujui sendiri. Jalur loket tidak punya pemeriksa kedua (hanya jejak audit), sama seperti Bendahara. Itu keputusan organisasi, dan audit log menjadi kontrolnya.

---

## 2. Prasyarat

- [ ] Fase 5.1 selesai: semua permission (`savings.deposit_own`, `savings.withdraw_own`, `savings.view_requests`, `savings.approve`, `savings.reject`, `audit.view`) sudah ada di tabel `permissions`, dan seluruh test hijau.
- [ ] Fase 3.2 selesai: `members.view_all` dan `members.delete` sudah ada.
- [ ] Git bersih, kondisi Fase 5.1 sudah di-commit sebagai titik aman.
- [ ] Periksa dulu isi database aktual:

```sql
SELECT id, code FROM roles ORDER BY id;
SELECT code FROM permissions ORDER BY id;
```

Harus ada role `SUPERADMIN`, `ANGGOTA`, dan ke-12 permission yang dipakai di bagian 3. Migration di bawah akan **berhenti dengan pesan jelas** kalau ada yang kurang.

### 2.1 Kondisi Awal dan Langkah 0: Reset Data Uji

**Kondisi saat ini:** password akun SUPERADMIN pertama tidak sengaja terlupa, sehingga dibuat akun SUPERADMIN kedua lewat `scripts/seed_superadmin.py`. Akibatnya sekarang ada **dua** akun SUPERADMIN, dan salah satunya tidak bisa dipakai (tidak ada yang tahu passwordnya). Sistem belum punya mekanisme reset password (belum dirancang di fase mana pun, lihat bagian 3 "ditunda"), jadi akun yang password-nya hilang tidak bisa dipulihkan lewat aplikasi.

**Keputusan:** karena seluruh data masih berupa data uji (belum ada transaksi atau anggota sungguhan), data **direset dulu sebelum mengerjakan Fase 5.2**. Ini lebih bersih daripada mempertahankan akun yang tidak terpakai, dan mengisi kepengurusan dari nol (bagian 6) memang memerlukan awal yang bersih: satu SUPERADMIN yang dikenal, tanpa anggota dan transaksi sisa percobaan.

#### Yang dihapus dan yang dipertahankan

| Dihapus (data uji) | Dipertahankan (struktur dan data referensi) |
| --- | --- |
| `users`, `user_roles`, `members` | Seluruh skema tabel dan enum |
| `savings_records`, `savings_requests` | `roles`, `permissions`, `role_permissions` (hasil seed migration) |
| `audit_logs` | `alembic_version` (riwayat migration) |
| `member_number_counters` (nomor anggota mulai lagi dari `001`) | |

#### Langkah

1. **Pastikan database yang ditunjuk benar.** Cek `DATABASE_URL` di `.env`. Pastikan itu database uji atau pengembangan, bukan database yang sudah berisi data sungguhan. Kalau ragu, berhenti dan jangan lanjut.
2. **Jalankan SQL reset** (di Supabase SQL Editor, atau lewat `psql`):

```sql
BEGIN;
TRUNCATE TABLE
    audit_logs, savings_requests, savings_records,
    user_roles, members, users, member_number_counters
RESTART IDENTITY CASCADE;
COMMIT;
```

`RESTART IDENTITY` mengembalikan nomor `id` ke 1 hanya untuk tabel-tabel di atas. Tabel `roles` dan `permissions` tidak disentuh, jadi seed role dan permission tetap ada. Untuk database demo di Docker (Fase 4), `TRUNCATE` tidak diperlukan. Cara paling mudah adalah menghapus container-nya lalu membuatnya ulang (database baru yang masih kosong):

```powershell
docker rm -f koperasi-demo-db
docker run -d --name koperasi-demo-db -e POSTGRES_DB=koperasi_demo -e POSTGRES_USER=koperasi_demo -e POSTGRES_PASSWORD=demo_only_password -p 55433:5432 postgres:16-alpine
alembic upgrade head
```

Setelah itu lanjut ke langkah 4 (buat SUPERADMIN). Pastikan `DATABASE_URL` mengarah ke `postgresql+psycopg2://koperasi_demo:demo_only_password@localhost:55433/koperasi_demo`. Cara ini hanya untuk database demo di Docker. Untuk Supabase atau database development, pakai SQL `TRUNCATE` di atas.

3. **Verifikasi hasilnya:**

```sql
SELECT
  (SELECT COUNT(*) FROM users)       AS users,        -- harus 0
  (SELECT COUNT(*) FROM members)     AS members,      -- harus 0
  (SELECT COUNT(*) FROM audit_logs)  AS audit_logs,   -- harus 0
  (SELECT COUNT(*) FROM roles)       AS roles,        -- harus 2 sebelum migration Langkah 1 (SUPERADMIN, ANGGOTA); 6 sesudahnya
  (SELECT COUNT(*) FROM permissions) AS permissions;  -- harus 15 (BUKAN 0: permission adalah data referensi, tidak dihapus)
```

4. **Buat satu SUPERADMIN baru** dari root proyek:

```powershell
python scripts/seed_superadmin.py
```

   **Simpan password di password manager saat itu juga.** Masalah yang membuat reset ini perlu adalah password yang terlupa, dan tidak ada jalan pemulihan lewat aplikasi. Kalau hanya ada satu SUPERADMIN dan passwordnya hilang lagi, satu-satunya jalan adalah reset ulang seperti ini.

5. **Lanjutkan ke Langkah 1** (migration seed role jabatan di bagian 4).

#### Dua catatan penting

- **Reset ini hanya boleh dilakukan sekali, sebelum sistem dipakai sungguhan.** Prinsip audit kita adalah append-only: baris `audit_logs` tidak pernah dihapus (Fase 5.1 bagian 9). Menghapus audit log hanya bisa diterima selama isinya masih jejak percobaan. Begitu ada transaksi atau anggota nyata, jangan pernah `TRUNCATE` tabel ini. Masalah seperti akun terkunci diselesaikan dengan cara lain.
- **Setelah reset, hanya ada satu SUPERADMIN.** Pelindung "SUPERADMIN terakhir" di `role_service` (Langkah 2) akan menolak pencabutan role itu. Itu perilaku yang diinginkan, bukan kesalahan. Disarankan membuat satu SUPERADMIN cadangan kelak dengan password yang disimpan terpisah, supaya akun terkunci tidak lagi memaksa reset.

## 3. Cakupan

### Termasuk
- Migration seed 4 role jabatan + role_permissions (data-driven, idempoten, fail-loud).
- `role_repository`, `role_service` (`assign_role`, `revoke_role`, `list_user_roles`), exception baru.
- Script `scripts/assign_role.py` (`assign` / `revoke` / `list`), dengan audit `ASSIGN_ROLE` / `REVOKE_ROLE`.
- Test matriks: isi tabel `role_permissions`, perilaku endpoint per role, penggabungan banyak role, dan test `role_service`.

### Tidak termasuk (ditunda)
| Item | Alasan |
| --- | --- |
| Endpoint HTTP untuk mengelola role (`POST /users/{id}/roles`) | Jumlah pengurus kecil dan jarang berubah. Script sudah cukup. `role_service` sengaja dibuat bisa dipakai ulang, jadi endpoint nanti tinggal tipis. |
| Role untuk Penasehat dan Pengelola sembako | Belum ada fitur relevan. |
| Mencabut hak keuangan dari `SUPERADMIN` | Lihat bagian 9. |
| Mekanisme reset password (lupa password) | Belum dirancang di fase mana pun. Dibutuhkan desain tersendiri (token sekali pakai atau reset oleh SUPERADMIN). Untuk sementara, simpan password SUPERADMIN di password manager. |
| Masa jabatan (tanggal mulai/berakhir role) | Bisa ditangani dengan mencabut role lewat script saat pengurus berganti. |
| Pembaruan frontend (menu per role, endpoint `/auth/me`) | Di luar cakupan fase ini sesuai permintaan. Dampaknya dicatat di bagian 10. |

---

## 4. Langkah 1 — Migration seed role jabatan

### Kenapa satu migration berisi definisi data (bukan SQL panjang)

Seluruh matriks ditulis sebagai satu struktur Python di atas migration, lalu dijalankan oleh satu loop. Ini lebih mudah dibaca dan diperiksa terhadap tabel di bagian 1 daripada puluhan baris `INSERT`.

Tiga hal yang dijaga, dengan alasan yang sama seperti Fase 5.1:

- **Fail-loud:** kalau ada permission yang belum ada, migration berhenti dengan daftar kode yang hilang. Tanpa pengecekan ini, `INSERT ... SELECT` akan diam-diam menyisipkan 0 baris untuk permission yang hilang, dan role terlihat "ada" tetapi kurang hak.
- **Sequence:** tabel `roles` pernah disisipi id eksplisit (1 dan 2) di Fase 2A, sehingga sequence-nya tertinggal. `setval` dulu, baru `INSERT` tanpa id (alasan lengkap di Fase 5.1 bagian 5).
- **Idempoten:** `ON CONFLICT DO NOTHING`, aman dijalankan ulang.

```bash
alembic revision -m "seed officer roles"
```

```python
# alembic/versions/xxxx_seed_officer_roles.py
import sqlalchemy as sa
from alembic import op

# Snapshot kesepakatan pada saat migration ini ditulis.
# Perubahan matriks di masa depan = migration BARU, jangan mengedit migration ini.
ROLES = {
    "SEKRETARIS": ("Sekretaris", [
        "members.view_pending", "members.view_all",
        "members.approve", "members.reject", "members.delete",
    ]),
    "BENDAHARA": ("Bendahara", [
        "members.view_all",
        "savings.deposit", "savings.withdraw", "savings.view_all",
        "savings.view_requests", "savings.approve", "savings.reject",
    ]),
    "KETUA_PENGURUS": ("Ketua Pengurus", [
        "members.view_pending", "members.view_all",
        "members.approve", "members.reject", "members.delete",
        "savings.deposit", "savings.withdraw", "savings.view_all",
        "savings.view_requests", "savings.approve", "savings.reject",
        "audit.view",
    ]),
    "PENGAWAS": ("Pengawas", [
        "members.view_pending", "members.view_all",
        "savings.view_all", "savings.view_requests",
        "audit.view",
    ]),
}


def upgrade() -> None:
    conn = op.get_bind()

    needed = sorted({code for _name, perms in ROLES.values() for code in perms})
    found = {
        row[0] for row in conn.execute(
            sa.text("SELECT code FROM permissions WHERE code = ANY(:codes)"), {"codes": needed}
        )
    }
    missing = [code for code in needed if code not in found]
    if missing:
        raise RuntimeError(
            "Permission berikut belum ada: " + ", ".join(missing) +
            ". Jalankan migration Fase 3.2 dan Fase 5.1 lebih dulu."
        )

    # Majukan sequence supaya INSERT tanpa id tidak bentrok dengan id eksplisit migration lama
    op.execute(
        "SELECT setval(pg_get_serial_sequence('roles', 'id'), "
        "(SELECT COALESCE(MAX(id), 1) FROM roles))"
    )

    for role_code, (role_name, perm_codes) in ROLES.items():
        conn.execute(
            sa.text("INSERT INTO roles (code, name) VALUES (:code, :name) ON CONFLICT (code) DO NOTHING"),
            {"code": role_code, "name": role_name},
        )
        for perm_code in perm_codes:
            conn.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id, permission_id) "
                    "SELECT r.id, p.id FROM roles r, permissions p "
                    "WHERE r.code = :role AND p.code = :perm ON CONFLICT DO NOTHING"
                ),
                {"role": role_code, "perm": perm_code},
            )


def downgrade() -> None:
    conn = op.get_bind()
    codes = list(ROLES.keys())
    # PERHATIAN: penugasan role ke user (user_roles) ikut hilang. Downgrade = membatalkan seluruh role ini.
    conn.execute(sa.text(
        "DELETE FROM user_roles WHERE role_id IN (SELECT id FROM roles WHERE code = ANY(:codes))"), {"codes": codes})
    conn.execute(sa.text(
        "DELETE FROM role_permissions WHERE role_id IN (SELECT id FROM roles WHERE code = ANY(:codes))"), {"codes": codes})
    conn.execute(sa.text("DELETE FROM roles WHERE code = ANY(:codes)"), {"codes": codes})
```

> **Kalau matriks berubah setelah migration ini terlanjur dijalankan** di database mana pun, jangan mengedit file ini. Buat migration baru yang hanya menambah atau menghapus baris `role_permissions` yang berubah, dan ubah `EXPECTED` di test pada commit yang sama. Edit langsung hanya aman selama migration ini belum pernah dijalankan di database mana pun.

**Checklist verifikasi:**
- [ ] `alembic upgrade head` sukses di database dev dan di database kosong (`docker compose -f docker-compose.test.yml down -v`, lalu jalankan suite).
- [ ] `alembic downgrade -1` lalu `alembic upgrade head` sukses.
- [ ] Query ini menampilkan 5 role pengurus dengan jumlah permission sesuai tabel (Sekretaris 5, Bendahara 7, Ketua 12, Pengawas 5):

```sql
SELECT r.code, COUNT(rp.permission_id) AS jumlah
FROM roles r LEFT JOIN role_permissions rp ON rp.role_id = r.id
GROUP BY r.code ORDER BY r.code;
```

---

## 5. Langkah 2 — Exception, repository, dan service pemberian role

### 5.1 Exception baru

```python
# app/core/exceptions.py — tambahan (semua status_code 400 dari AppError)
class UserNotFoundError(AppError):
    pass

class RoleNotFoundError(AppError):
    pass

class RoleAlreadyAssignedError(AppError):
    pass

class RoleNotAssignedError(AppError):
    pass

class LastSuperadminError(AppError):
    pass
```

### 5.2 Repository

```python
# app/repositories/role_repository.py
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from app.models.role import Role, user_roles


def get_by_code(db: Session, code: str) -> Role | None:
    return db.query(Role).filter(Role.code == code).first()


def list_codes_for_user(db: Session, user_id: int) -> list[str]:
    rows = (
        db.query(Role.code)
        .join(user_roles, user_roles.c.role_id == Role.id)
        .filter(user_roles.c.user_id == user_id)
        .order_by(Role.code)
        .all()
    )
    return [row[0] for row in rows]


def user_has_role(db: Session, user_id: int, role_id: int) -> bool:
    stmt = select(func.count()).select_from(user_roles).where(
        user_roles.c.user_id == user_id, user_roles.c.role_id == role_id)
    return db.execute(stmt).scalar_one() > 0


def add_user_role(db: Session, user_id: int, role_id: int) -> None:
    db.execute(user_roles.insert().values(user_id=user_id, role_id=role_id))   # tanpa commit


def remove_user_role(db: Session, user_id: int, role_id: int) -> None:
    db.execute(user_roles.delete().where(
        user_roles.c.user_id == user_id, user_roles.c.role_id == role_id))     # tanpa commit


def count_users_with_role(db: Session, role_id: int) -> int:
    stmt = select(func.count()).select_from(user_roles).where(user_roles.c.role_id == role_id)
    return db.execute(stmt).scalar_one()
```

### 5.3 Service

```python
# app/services/role_service.py
from sqlalchemy.orm import Session
from app.core.exceptions import (
    UserNotFoundError, RoleNotFoundError, RoleAlreadyAssignedError,
    RoleNotAssignedError, LastSuperadminError,
)
from app.repositories import role_repository, user_repository, audit_log_repository

SUPERADMIN_CODE = "SUPERADMIN"


def _load(db: Session, username: str, role_code: str):
    user = user_repository.get_by_username(db, username)
    if user is None:
        raise UserNotFoundError(f"User '{username}' tidak ditemukan")
    role = role_repository.get_by_code(db, role_code)
    if role is None:
        raise RoleNotFoundError(f"Role '{role_code}' tidak ditemukan")
    return user, role


def list_user_roles(db: Session, username: str) -> list[str]:
    user = user_repository.get_by_username(db, username)
    if user is None:
        raise UserNotFoundError(f"User '{username}' tidak ditemukan")
    return role_repository.list_codes_for_user(db, user.id)


def assign_role(db: Session, username: str, role_code: str, actor_user_id: int) -> list[str]:
    try:
        user, role = _load(db, username, role_code)
        before = role_repository.list_codes_for_user(db, user.id)
        if role.code in before:
            raise RoleAlreadyAssignedError(f"User '{username}' sudah memiliki role {role.code}")

        role_repository.add_user_role(db, user.id, role.id)
        db.flush()
        after = role_repository.list_codes_for_user(db, user.id)

        audit_log_repository.create(
            db, user_id=actor_user_id, action="ASSIGN_ROLE", entity="user", entity_id=user.id,
            old_value={"roles": before}, new_value={"roles": after},
        )
        db.commit()
        return after
    except Exception:
        db.rollback()
        raise


def revoke_role(db: Session, username: str, role_code: str, actor_user_id: int) -> list[str]:
    try:
        user, role = _load(db, username, role_code)
        before = role_repository.list_codes_for_user(db, user.id)
        if role.code not in before:
            raise RoleNotAssignedError(f"User '{username}' tidak memiliki role {role.code}")

        # Jaga-jaga terkunci: sistem tidak boleh kehilangan SUPERADMIN terakhir
        if role.code == SUPERADMIN_CODE and role_repository.count_users_with_role(db, role.id) <= 1:
            raise LastSuperadminError("Tidak boleh mencabut SUPERADMIN terakhir")

        role_repository.remove_user_role(db, user.id, role.id)
        db.flush()
        after = role_repository.list_codes_for_user(db, user.id)

        audit_log_repository.create(
            db, user_id=actor_user_id, action="REVOKE_ROLE", entity="user", entity_id=user.id,
            old_value={"roles": before}, new_value={"roles": after},
        )
        db.commit()
        return after
    except Exception:
        db.rollback()
        raise
```

Poin penting:

- **Pelaku (`actor_user_id`) selalu tercatat.** Mengubah role adalah tindakan paling sensitif di sistem ini, karena itu cara seseorang mendapat hak menyetujui uang. `old_value` dan `new_value` menyimpan daftar role sebelum dan sesudah, sehingga jawaban atas "siapa memberi Bendahara hak ini, kapan" ada di `GET /audit-logs?entity=user&entity_id=<id>`.
- **Mengulang pemberian role ditolak, bukan diam-diam diabaikan.** Pesan yang jelas lebih baik daripada operasi yang tampak berhasil padahal tidak mengubah apa pun.
- **Pelindung SUPERADMIN terakhir** mencegah sistem terkunci tanpa seorang pun yang bisa memberi role.
- **Satu transaksi atomik:** perubahan `user_roles` dan audit tersimpan bersama atau batal bersama, sama seperti service lain.

---

## 6. Langkah 3 — Script CLI `scripts/assign_role.py`

Script ini hanyalah pembungkus tipis di atas `role_service`. Logika tidak boleh ditulis di sini (aturan layering yang sama: logika bisnis di service, bukan di script/router).

```python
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
```

### Cara memakai (PowerShell, dari root proyek)

Script punya **tiga perintah**. Tiga baris di bawah ini adalah **contoh pemakaian masing-masing perintah (semacam menu), bukan langkah yang dijalankan berurutan**. Saat pertama kali mengisi kepengurusan, kamu hanya memakai `assign` (lihat "Alur pertama kali" di bawah). `list` dipakai untuk memeriksa, dan `revoke` hanya kalau ada yang perlu dicabut.

```powershell
python scripts/assign_role.py list   --username UB2018-002
python scripts/assign_role.py assign --actor admin --username UB2018-002 --role SEKRETARIS
python scripts/assign_role.py revoke --actor admin --username UB2018-002 --role SEKRETARIS
```

| Perintah | Artinya | Kapan dipakai | Contoh hasil |
| --- | --- | --- | --- |
| `list` | **Melihat** role apa saja yang dimiliki sebuah akun. Tidak mengubah apa pun. | Untuk memeriksa, sebelum atau sesudah `assign`/`revoke`. | `Role 'UB2018-002': ANGGOTA, SEKRETARIS` |
| `assign` | **Memberi** satu role jabatan ke sebuah akun. Role yang sudah ada tidak dihapus, role baru ditambahkan. | Saat mengisi kepengurusan, atau saat ada pengurus baru. | `Berhasil. Role 'UB2018-002' sekarang: ANGGOTA, SEKRETARIS` |
| `revoke` | **Mencabut** satu role dari sebuah akun. Akunnya tetap ada, hanya haknya yang hilang. | Saat pengurus berganti atau salah memberi role. | `Berhasil. Role 'UB2018-002' sekarang: ANGGOTA` |

Parameter yang dipakai: `--username` adalah akun target (untuk anggota berarti nomor identitas yang diisi saat mendaftar), `--role` adalah kode role (misalnya `BENDAHARA`), dan `--actor` adalah username SUPERADMIN yang menjalankan perintah (untuk dicatat di audit log). `list` tidak butuh `--actor` karena hanya membaca.

> **Peringatan:** script memakai `DATABASE_URL` dari `.env`, sama seperti script sebelumnya. Periksa dulu database mana yang sedang ditunjuk sebelum menjalankan `assign`/`revoke`.
>
> **Batasan yang jujur:** `--actor` hanyalah pernyataan siapa yang menjalankan, bukan autentikasi. Yang benar-benar melindungi adalah siapa yang punya akses ke server dan `.env`-nya. Nilai `--actor` tetap berguna karena menghasilkan jejak audit yang bisa ditanyakan, dan karena script menolak nama yang bukan SUPERADMIN.

### Alur pertama kali (mengisi kepengurusan dari nol)

Ada masalah "ayam dan telur": role jabatan butuh akun, akun anggota butuh persetujuan, persetujuan butuh role. `SUPERADMIN` yang memecahkannya.

Username dan password awal semua akun sudah disiapkan di file terpisah **`Kredensial_Awal_Pengurus_RAHASIA.md`** (berisi password, jadi tidak ditaruh di dokumen roadmap ini).

1. **`alembic upgrade head`, hanya kalau belum dijalankan setelah migration Fase 5.2 dibuat.** Migration lama (Fase 1 sampai 5.1) memang sudah ada di databasemu. Yang baru adalah migration seed role jabatan (Langkah 1), dan inilah yang membuat role `SEKRETARIS`, `BENDAHARA`, `KETUA_PENGURUS`, `PENGAWAS`. Kalau Langkah 1 sudah kamu jalankan, perintah ini tidak melakukan apa-apa (aman diulang). Cek dengan `alembic current`.
2. Tiap orang di tabel kredensial didaftarkan lewat `POST /members/register` di `/docs`, memakai username dan password dari tabel. Nama lengkap diisi sendiri.
3. Login SUPERADMIN, setujui semua pendaftaran (`/members/{id}/approve`).
4. Beri role jabatan lewat `assign`, satu per akun:

```powershell
python scripts/assign_role.py assign --actor admin --username UB2018-001 --role KETUA_PENGURUS
python scripts/assign_role.py assign --actor admin --username UB2018-002 --role SEKRETARIS
python scripts/assign_role.py assign --actor admin --username UB2018-003 --role BENDAHARA
python scripts/assign_role.py assign --actor admin --username UB2018-004 --role BENDAHARA
python scripts/assign_role.py assign --actor admin --username UB2018-005 --role PENGAWAS
python scripts/assign_role.py assign --actor admin --username UB2018-006 --role PENGAWAS
python scripts/assign_role.py assign --actor admin --username UB2018-007 --role PENGAWAS
```

   Akun 008 sampai 010 (Penasehat dan Pengelola) tidak diberi role jabatan.
5. **Verifikasi** (dua cara, keduanya hanya membaca):

   **a. `list` per akun:** menjawab "akun ini sekarang punya role apa?". Jalankan untuk tiap akun yang baru diberi role dan bandingkan dengan tabel kredensial. Hasil yang benar misalnya:

```powershell
python scripts/assign_role.py list --username UB2018-003
# Role 'UB2018-003': ANGGOTA, BENDAHARA
```

   **b. `GET /audit-logs?action=ASSIGN_ROLE`:** menjawab "siapa yang memberi role, kapan, dan perubahannya apa?". Ini endpoint API, bukan script. Di `/docs`, login sebagai SUPERADMIN (`POST /auth/login`), klik **Authorize** dan tempel token, lalu buka `GET /audit-logs`, isi `action` dengan `ASSIGN_ROLE`, dan **Execute**. Hasilnya satu baris per `assign` yang kamu jalankan, masing-masing berisi `actor_username` (= `admin`), `entity_id` (id akun target), `old_value` (role sebelum) dan `new_value` (role sesudah), serta waktunya. Jumlah barisnya harus sama dengan jumlah perintah `assign` tadi (7 baris). Kalau ada yang kurang, berarti ada `assign` yang gagal atau terlewat.

   Bedanya: `list` memperlihatkan **keadaan sekarang**, audit log memperlihatkan **riwayat perubahan**. Dua-duanya perlu, karena `list` tidak bisa memberi tahu siapa yang memberikan role itu.

Gunakan database uji atau demo (bukan produksi), sesuai pola Fase 4.

**Checklist verifikasi:**
- [ ] `assign` berhasil: output menampilkan role baru, dan baris audit `ASSIGN_ROLE` muncul.
- [ ] `assign` ulang untuk role yang sama → `GAGAL: ... sudah memiliki role ...`, kode keluar `1`.
- [ ] `--actor` berupa akun non-SUPERADMIN atau tidak ada → `GAGAL`, tidak ada perubahan di database.
- [ ] `revoke` SUPERADMIN terakhir → `GAGAL: Tidak boleh mencabut SUPERADMIN terakhir`.

---

## 7. Struktur File Terkait

| File | Status |
| --- | --- |
| `alembic/versions/xxxx_seed_officer_roles.py` | Baru |
| `app/core/exceptions.py` | Diubah: + 5 exception |
| `app/repositories/role_repository.py` | Baru |
| `app/services/role_service.py` | Baru |
| `scripts/assign_role.py` | Baru |
| `tests/integration/test_role_matrix.py` | Baru |
| `tests/integration/test_role_service.py` | Baru |

Tidak ada perubahan pada `app/routers/`, `core/security.py`, model, schema, maupun `frontend/`.

---

## 8. Langkah 4 — Test Matriks Permission

### Pendekatan: dua lapis pembuktian

1. **Lapis data:** isi `role_permissions` untuk tiap role harus **persis sama** dengan kesepakatan. "Persis" artinya kurang atau lebih satu permission pun merah.
2. **Lapis perilaku:** user dengan role X benar-benar **diizinkan** (bukan `403`) pada endpoint yang seharusnya, dan **ditolak** (`403`) pada yang tidak. Lapis ini menangkap kesalahan yang tidak terlihat di tabel, misalnya endpoint yang salah memakai permission.

Tabel kesepakatan (`EXPECTED`) sengaja **ditulis ulang di dalam test**, bukan diimpor dari migration. Test yang membaca jawabannya dari sumber yang sama dengan yang diuji tidak bisa gagal. Duplikasi di sini disengaja: itulah fungsi test sebagai pihak kedua yang memeriksa.

Test memakai database hasil `alembic upgrade head` di Docker (Fase 2.1), jadi **seed migration yang sungguhan** yang diuji. Role diambil lewat `get_or_create_role`, yang akan menemukan role hasil seed.

### 8.1 `tests/integration/test_role_matrix.py`

```python
# File: tests/integration/test_role_matrix.py (file baru)
import pytest
from sqlalchemy import text

from tests.factories.user_factory import (
    create_user, get_or_create_role, assign_role, make_auth_headers,
)

# Kesepakatan (bagian 1 dokumen Fase 5.2). Ditulis ulang di sini dengan sengaja.
EXPECTED = {
    "ANGGOTA": {
        "savings.view_own", "savings.deposit_own", "savings.withdraw_own",
    },
    "SEKRETARIS": {
        "members.view_pending", "members.view_all",
        "members.approve", "members.reject", "members.delete",
    },
    "BENDAHARA": {
        "members.view_all",
        "savings.deposit", "savings.withdraw", "savings.view_all",
        "savings.view_requests", "savings.approve", "savings.reject",
    },
    "KETUA_PENGURUS": {
        "members.view_pending", "members.view_all",
        "members.approve", "members.reject", "members.delete",
        "savings.deposit", "savings.withdraw", "savings.view_all",
        "savings.view_requests", "savings.approve", "savings.reject",
        "audit.view",
    },
    "PENGAWAS": {
        "members.view_pending", "members.view_all",
        "savings.view_all", "savings.view_requests",
        "audit.view",
    },
}

# SUPERADMIN tidak diubah di Fase 5.2: pastikan tidak ada yang hilang.
SUPERADMIN_MUST_KEEP = {
    "members.view_pending", "members.approve", "members.reject",
    "members.view_all", "members.delete",
    "savings.view_own", "savings.view_all", "savings.deposit", "savings.withdraw",
    "savings.view_requests", "savings.approve", "savings.reject", "audit.view",
}

# (method, path, body, permission yang seharusnya dibutuhkan)
# Id 999999 sengaja tidak ada: izin lolos -> 400/200/204 (apa pun selain 403); izin ditolak -> 403.
_LOKET_BODY = {"member_id": 999999, "savings_type": "SUKARELA", "amount": "1000"}
ENDPOINTS = [
    ("GET",    "/members/pending",                              None,        "members.view_pending"),
    ("GET",    "/members",                                      None,        "members.view_all"),
    ("POST",   "/members/999999/approve",                       None,        "members.approve"),
    ("POST",   "/members/999999/reject",                        None,        "members.reject"),
    ("DELETE", "/members/999999",                               None,        "members.delete"),
    ("POST",   "/savings/deposit",                              _LOKET_BODY, "savings.deposit"),
    ("POST",   "/savings/withdraw",                             _LOKET_BODY, "savings.withdraw"),
    ("GET",    "/savings/balance/999999?savings_type=SUKARELA", None,        "savings.view_all"),
    ("GET",    "/savings/requests/pending",                     None,        "savings.view_requests"),
    ("POST",   "/savings/requests/999999/approve",              None,        "savings.approve"),
    ("POST",   "/savings/requests/999999/reject",               None,        "savings.reject"),
    ("GET",    "/audit-logs",                                   None,        "audit.view"),
]


def _permissions_of_role(db_session, role_code: str) -> set[str]:
    rows = db_session.execute(text(
        "SELECT p.code FROM role_permissions rp "
        "JOIN roles r ON r.id = rp.role_id "
        "JOIN permissions p ON p.id = rp.permission_id "
        "WHERE r.code = :code"), {"code": role_code}).fetchall()
    return {row[0] for row in rows}


@pytest.mark.integration
@pytest.mark.parametrize("role_code", list(EXPECTED))
def test_role_has_exactly_the_agreed_permissions(db_session, role_code):
    actual = _permissions_of_role(db_session, role_code)
    assert actual == EXPECTED[role_code], (
        f"{role_code}: kurang={sorted(EXPECTED[role_code] - actual)} "
        f"berlebih={sorted(actual - EXPECTED[role_code])}"
    )


@pytest.mark.integration
def test_superadmin_keeps_its_existing_permissions(db_session):
    actual = _permissions_of_role(db_session, "SUPERADMIN")
    assert SUPERADMIN_MUST_KEEP <= actual, f"SUPERADMIN kehilangan: {sorted(SUPERADMIN_MUST_KEEP - actual)}"


@pytest.mark.integration
def test_anggota_has_no_officer_permissions(db_session):
    forbidden = {"savings.deposit", "savings.withdraw", "savings.approve", "savings.reject",
                 "members.approve", "members.delete", "audit.view"}
    assert not (_permissions_of_role(db_session, "ANGGOTA") & forbidden)


def _check_endpoints(client, headers, granted: set[str]) -> list[str]:
    mismatches = []
    for method, path, body, required in ENDPOINTS:
        response = client.request(method, path, json=body, headers=headers)
        allowed = required in granted
        if allowed and response.status_code == 403:
            mismatches.append(f"{method} {path}: seharusnya DIIZINKAN ({required}) tapi 403")
        if not allowed and response.status_code != 403:
            mismatches.append(f"{method} {path}: seharusnya DITOLAK ({required}) tapi {response.status_code}")
    return mismatches


@pytest.mark.integration
@pytest.mark.api
@pytest.mark.parametrize("role_code", list(EXPECTED))
def test_endpoint_access_matches_role_matrix(client, db_session, role_code):
    user = create_user(db_session, username=f"matrix-{role_code.lower()}")
    assign_role(db_session, user, get_or_create_role(db_session, role_code))
    db_session.commit()   # WAJIB commit (bukan flush): service melakukan rollback saat error, lihat catatan di bawah

    mismatches = _check_endpoints(client, make_auth_headers(user), EXPECTED[role_code])

    assert not mismatches, "\n".join(mismatches)


@pytest.mark.integration
@pytest.mark.api
def test_user_with_two_roles_gets_union_of_permissions(client, db_session):
    user = create_user(db_session, username="matrix-union")
    for code in ("SEKRETARIS", "BENDAHARA"):
        assign_role(db_session, user, get_or_create_role(db_session, code))
    db_session.commit()   # WAJIB commit (bukan flush): service melakukan rollback saat error, lihat catatan di bawah

    granted = EXPECTED["SEKRETARIS"] | EXPECTED["BENDAHARA"]
    mismatches = _check_endpoints(client, make_auth_headers(user), granted)

    assert not mismatches, "\n".join(mismatches)


@pytest.mark.integration
@pytest.mark.api
def test_user_without_any_role_is_denied_everywhere(client, db_session):
    user = create_user(db_session, username="matrix-no-role")
    db_session.commit()   # WAJIB commit (bukan flush): service melakukan rollback saat error, lihat catatan di bawah

    mismatches = _check_endpoints(client, make_auth_headers(user), granted=set())

    assert not mismatches, "\n".join(mismatches)
```

Yang perlu dipahami, bukan sekadar disalin:

- **Kenapa test memakai `db_session.commit()`, bukan `flush()`, sebelum memanggil endpoint atau service yang bisa error.** Service kita memanggil `db.rollback()` saat terjadi error (aturan atomik sejak Fase 2A). Di test, `db_session` adalah satu session yang dibungkus savepoint. `rollback()` di dalam service mengembalikan sesi ke awal savepoint itu, sehingga **data setup test yang baru di-`flush()` (user dan penugasan role) ikut lenyap**. Akibatnya request berikutnya dalam test yang sama memakai token user yang sudah tidak ada dan ditolak `403`, padahal bukan bug aplikasi. `commit()` melepas savepoint (datanya aman di transaksi luar yang tetap di-rollback di akhir test), jadi rollback berikutnya tidak menyentuh data setup. Pola ini sama dengan test audit atomik di Fase 2.1 bagian 10.6.
- **"Diizinkan = bukan 403"**, bukan "= 200". Endpoint yang diizinkan tetap boleh menjawab `400` karena id `999999` memang tidak ada. Yang diuji di sini hanya **gerbang izinnya**, bukan hasil bisnisnya (itu sudah diuji di fase masing-masing). Ini mengandalkan fakta bahwa `require_permission` dievaluasi sebelum isi endpoint dijalankan (Fase 2.1 bagian 9.6).
- `ANGGOTA` tidak diikutkan ke daftar `ENDPOINTS` yang `*_own`, karena endpoint `/me` sudah diuji di Fase 5.1 dengan data anggota sungguhan.
- Test lapis data pada `ANGGOTA` memakai perbandingan persis. Kalau ada test lain yang tidak sengaja ter-commit dan menempelkan permission ke role seed, test ini langsung merah dan berfungsi sebagai pendeteksi kebocoran data uji.

### 8.2 `tests/integration/test_role_service.py`

```python
# File: tests/integration/test_role_service.py (file baru)
import pytest
from app.core.exceptions import (
    RoleAlreadyAssignedError, RoleNotAssignedError, RoleNotFoundError,
    UserNotFoundError, LastSuperadminError,
)
from app.models.audit_log import AuditLog
from app.services import role_service
from tests.factories.user_factory import create_user


@pytest.mark.integration
def test_assign_role_adds_role_and_writes_audit(db_session):
    actor = create_user(db_session, username="role-actor")
    target = create_user(db_session, username="role-target")

    roles = role_service.assign_role(db_session, "role-target", "BENDAHARA", actor_user_id=actor.id)

    assert roles == ["BENDAHARA"]
    log = db_session.query(AuditLog).filter(
        AuditLog.action == "ASSIGN_ROLE", AuditLog.entity == "user", AuditLog.entity_id == target.id).one()
    assert log.user_id == actor.id
    assert log.old_value == {"roles": []}
    assert log.new_value == {"roles": ["BENDAHARA"]}


@pytest.mark.integration
def test_assign_same_role_twice_is_rejected(db_session):
    actor = create_user(db_session, username="role-actor-dup")
    create_user(db_session, username="role-target-dup")
    role_service.assign_role(db_session, "role-target-dup", "SEKRETARIS", actor_user_id=actor.id)

    with pytest.raises(RoleAlreadyAssignedError):
        role_service.assign_role(db_session, "role-target-dup", "SEKRETARIS", actor_user_id=actor.id)


@pytest.mark.integration
def test_assign_unknown_user_or_role_is_rejected(db_session):
    actor = create_user(db_session, username="role-actor-unk")
    create_user(db_session, username="role-target-unk")
    db_session.commit()   # lindungi data setup dari rollback yang dilakukan service saat error pertama

    with pytest.raises(UserNotFoundError):
        role_service.assign_role(db_session, "tidak-ada", "BENDAHARA", actor_user_id=actor.id)
    with pytest.raises(RoleNotFoundError):
        role_service.assign_role(db_session, "role-target-unk", "ROLE_NGAWUR", actor_user_id=actor.id)


@pytest.mark.integration
def test_revoke_role_removes_role_and_writes_audit(db_session):
    actor = create_user(db_session, username="role-actor-rev")
    target = create_user(db_session, username="role-target-rev")
    role_service.assign_role(db_session, "role-target-rev", "PENGAWAS", actor_user_id=actor.id)

    roles = role_service.revoke_role(db_session, "role-target-rev", "PENGAWAS", actor_user_id=actor.id)

    assert roles == []
    log = db_session.query(AuditLog).filter(
        AuditLog.action == "REVOKE_ROLE", AuditLog.entity_id == target.id).one()
    assert log.old_value == {"roles": ["PENGAWAS"]}
    assert log.new_value == {"roles": []}


@pytest.mark.integration
def test_revoke_role_not_held_is_rejected(db_session):
    actor = create_user(db_session, username="role-actor-nh")
    create_user(db_session, username="role-target-nh")

    with pytest.raises(RoleNotAssignedError):
        role_service.revoke_role(db_session, "role-target-nh", "BENDAHARA", actor_user_id=actor.id)


@pytest.mark.integration
def test_cannot_revoke_last_superadmin(db_session):
    actor = create_user(db_session, username="role-actor-last")
    sole = create_user(db_session, username="role-sole-superadmin")
    role_service.assign_role(db_session, "role-sole-superadmin", "SUPERADMIN", actor_user_id=actor.id)

    with pytest.raises(LastSuperadminError):
        role_service.revoke_role(db_session, "role-sole-superadmin", "SUPERADMIN", actor_user_id=actor.id)

    assert role_service.list_user_roles(db_session, "role-sole-superadmin") == ["SUPERADMIN"]


@pytest.mark.integration
def test_can_revoke_superadmin_when_another_exists(db_session):
    actor = create_user(db_session, username="role-actor-two")
    create_user(db_session, username="role-sa-1")
    create_user(db_session, username="role-sa-2")
    role_service.assign_role(db_session, "role-sa-1", "SUPERADMIN", actor_user_id=actor.id)
    role_service.assign_role(db_session, "role-sa-2", "SUPERADMIN", actor_user_id=actor.id)

    roles = role_service.revoke_role(db_session, "role-sa-1", "SUPERADMIN", actor_user_id=actor.id)

    assert roles == []
```

> **Test `last_superadmin` mengandaikan tabel `user_roles` tidak berisi SUPERADMIN lain di database test.** Itu benar selama test lain memakai `db_session` (di-rollback) dan tidak ada migration yang membuat user (`test_migrations` memang mengharapkan `users` kosong). Kalau test ini gagal karena ada SUPERADMIN lain, cari test yang meninggalkan data ter-commit.

### 8.3 Penyesuaian test yang sudah ada

- `tests/migration/test_migrations.py`: tidak perlu diubah. Asersi `{"SUPERADMIN", "ANGGOTA"}.issubset(roles)` memakai `issubset`, jadi tetap lolos walau role bertambah, dan asersi `COUNT(*) FROM users == 0` tetap benar karena migration ini tidak membuat user.
- Pengecekan lengkap isi role sekarang ada di `test_role_matrix.py`.

### 8.4 Menjalankan

```powershell
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from test-runner
```

Hanya file baru saat debugging:

```powershell
docker compose -f docker-compose.test.yml up -d test-db
docker compose -f docker-compose.test.yml run --rm --entrypoint pytest test-runner -q tests/integration/test_role_matrix.py tests/integration/test_role_service.py
```

Kalau `test_endpoint_access_matches_role_matrix` gagal, pesannya langsung menyebut endpoint mana yang salah izin. Bedakan dua kemungkinan: seed migration yang keliru (lapis data ikut merah) atau endpoint yang memakai permission yang salah (hanya lapis perilaku yang merah).

---

## 9. Keputusan yang Sengaja Ditunda: Mencabut Hak dari `SUPERADMIN`

Idealnya `SUPERADMIN` hanya mengurus hal teknis (membuat akun, memberi role), sedangkan persetujuan dan uang menjadi urusan Sekretaris, Bendahara, dan Ketua. Itu berarti mencabut `savings.approve`, `savings.deposit`, `savings.withdraw`, dsb. dari `SUPERADMIN`.

**Tidak dilakukan di fase ini**, karena:

1. Selama belum ada akun pengurus yang benar-benar terdaftar dan diberi role, `SUPERADMIN` adalah satu-satunya yang bisa menyetujui pendaftaran mereka (alur bagian 6). Kalau haknya dicabut lebih dulu, sistem buntu.
2. Test lama (Fase 2.1 `test_migrations`) menegaskan `SUPERADMIN` memegang `members.*`. Mencabutnya mengubah kontrak yang sudah teruji.

Kapan dikerjakan: setelah seluruh pengurus punya akun dan role dan sudah dipakai beberapa saat. Caranya adalah migration baru yang menghapus baris `role_permissions` tertentu dari `SUPERADMIN`, bersama perubahan `SUPERADMIN_MUST_KEEP` di test. Itu sebaiknya dibahas dulu dengan pengurus.

---

## 10. Dampak yang Perlu Diketahui

| Hal | Dampak | Tindak lanjut |
| --- | --- | --- |
| Fase 3 bagian 6 ("Role lain menyusul sesuai kebutuhan organisasi") | Sekarang terpenuhi | Beri catatan di dokumen itu |
| Fase 5.1 bagian 12 (tabel dampak) | `SUPERADMIN` bukan lagi satu-satunya pemegang hak petugas | Tidak perlu mengubah kode |
| **Frontend Fase 4, `login()`** | Fungsi itu menganggap seseorang petugas kalau `GET /members/pending` berhasil. **Bendahara tidak punya `members.view_pending`**, jadi Bendahara akan diarahkan ke halaman anggota, bukan halaman petugas. | Bukan bug backend. Ditangani di fase frontend (misalnya endpoint `/auth/me` yang mengembalikan daftar permission). Sementara itu, halaman petugas hanya bisa dipakai Sekretaris, Ketua, dan SUPERADMIN, karena `petugas()` memerlukan `members.view_pending` **dan** `members.view_all` sekaligus. |
| `GET /audit-logs` menampilkan `actor_username` | Untuk akun anggota, username = **nomor identitas (NIK)**, jadi NIK pengurus tampil bagi pemegang `audit.view` (Ketua, Pengawas) | Pertimbangkan saat mendesain tampilan audit di frontend: tampilkan nama lengkap, bukan username. Tidak diubah di fase ini. |

Dampak pada Bendahara di tabel di atas adalah keputusan yang perlu kamu ambil: apakah Bendahara perlu `members.view_pending` agar bisa masuk ke halaman petugas? Ia hanya memberi hak **melihat** daftar pendaftar, bukan menyetujui. Matriks di bagian 1 sengaja tidak memberikannya.

---

## 11. Checklist Checkpoint Fase 5.2

Kerjakan berurutan, jalankan test tiap langkah, commit kecil per langkah.

* [ ] **CP-5.2.0:** Reset data uji (bagian 2.1): `TRUNCATE`, verifikasi, buat satu SUPERADMIN baru, simpan passwordnya.
* [ ] **CP-5.2.1:** Konfirmasi asumsi di bagian 1 (`members.delete` di Sekretaris dan Ketua sudah dikonfirmasi; `SUPERADMIN` tidak diubah masih perlu dikonfirmasi). Sesuaikan `ROLES` dan `EXPECTED` kalau berbeda.
* [ ] **CP-5.2.2:** Migration seed 4 role jabatan. Upgrade, downgrade, dan upgrade ulang sukses.
* [ ] **CP-5.2.3:** 5 exception baru, `role_repository`, `role_service`.
* [ ] **CP-5.2.4:** `scripts/assign_role.py` (`assign`, `revoke`, `list`), diuji manual di database demo.
* [ ] **CP-5.2.5:** `test_role_matrix.py` dan `test_role_service.py` hijau; seluruh test lama tetap hijau.
* [ ] **CP-5.2.6:** Uji manual end-to-end (bagian 12), perbarui catatan di dokumen terkait (bagian 10), commit.

## 12. Uji Manual End-to-End (Definisi Selesai)

1. Di database demo: `alembic upgrade head`, buat SUPERADMIN (`seed_superadmin.py`).
2. Daftarkan 3 anggota dummy (Sekretaris, Bendahara, Pengawas), setujui lewat SUPERADMIN.
3. `assign` role ke masing-masing lewat script. `list` menampilkan `ANGGOTA, <ROLE>`.
4. Login sebagai Sekretaris: `GET /members/pending` → 200; `DELETE /members/{id}` → bukan 403; `POST /savings/deposit` → **403**.
5. Login sebagai Bendahara: `GET /savings/requests/pending` → 200; `POST /members/{id}/approve` → **403**.
6. Login sebagai Pengawas: `GET /audit-logs` → 200; `POST /savings/requests/{id}/approve` → **403**.
7. `GET /audit-logs?action=ASSIGN_ROLE` memperlihatkan semua pemberian role, lengkap dengan pelakunya.
8. Seluruh suite Docker hijau.

## 13. Catatan Arsitektur dan Keputusan yang Sengaja Ditunda

- **Perubahan matriks di masa depan = migration baru.** Jangan mengedit migration seed yang sudah dijalankan: database lain yang sudah menjalankannya tidak akan ikut berubah, dan riwayat migration menjadi bohong. Ubah juga `EXPECTED` di test pada commit yang sama, supaya test dan migration selalu berubah bersamaan dan sadar.
- **Pengelola sembako dan Penasehat** mendapat role baru hanya saat ada fitur yang membutuhkannya. Role tanpa izin yang bermakna hanya menambah beban pemeliharaan.
- **Endpoint pengelolaan role lewat HTTP** (misalnya `roles.assign` untuk `SUPERADMIN`) baru dibangun bila script terasa tidak cukup. `role_service` sudah siap dipakai ulang, jadi tinggal router tipis dengan permission baru.
- **Masa jabatan dan pergantian pengurus:** saat ini ditangani dengan `revoke` lalu `assign` baru. Jejak lengkapnya ada di audit log. Kalau kebutuhan melacak "siapa Bendahara pada tahun X" muncul, itu butuh tabel riwayat jabatan sendiri (fase baru).
- Item yang ditunda dari daftar "Tidak termasuk" di bagian 3, kalau kelak dikerjakan, menjadi **fase baru dengan dokumen sendiri**, bukan diselipkan ke fase ini.

**Prinsip yang sama seperti fase sebelumnya:** test yang baik bukan yang selalu hijau, tapi yang jadi merah begitu aturan bisnis atau keamanan benar-benar dilanggar.
