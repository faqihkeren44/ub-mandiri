# Roadmap Koperasi — Fase 5.1: Izin Anggota Permanen, Transaksi Mandiri dengan Validasi Petugas, dan Kelengkapan Audit Log

## Catatan Editorial

Dokumen ini menggabungkan empat kebutuhan yang muncul setelah Fase 4 (frontend) berjalan:

1. **Seed permission `savings.view_own` untuk role `ANGGOTA`** menjadi migration resmi. Di Fase 4 bagian 6 langkah 4, ini hanya `INSERT` manual untuk keperluan uji. Sekarang menjadi bagian permanen proyek.
2. **Endpoint transaksi mandiri anggota**: `POST /savings/deposit/me` dan `POST /savings/withdraw/me`, yang tidak menerima `member_id` sama sekali.
3. **Validasi petugas atas transaksi yang diajukan anggota.** Transaksi anggota tidak langsung masuk `savings_records`, tetapi menunggu disetujui petugas.
4. **Audit log yang lengkap dan bisa dibaca** untuk menjawab "siapa yang menyetujui, menolak, atau menghapus data anggota", dan "siapa yang memvalidasi transaksi".

### Keputusan desain utama (dibaca dulu sebelum mengerjakan)

**Keputusan 1: transaksi anggota = pengajuan (`savings_requests`), bukan transaksi langsung.**
Kalau `deposit/me` langsung menulis `savings_records`, tidak ada validasi petugas. Kalau diberi flag `is_validated` di `savings_records`, tabel itu tidak lagi append-only murni dan semua query `SUM()` saldo harus ingat memfilter flag tersebut (satu lupa saja, saldo salah). Solusi yang lebih bersih: tabel baru `savings_requests` menampung pengajuan. Baris di `savings_records` baru dibuat **saat petugas menyetujui**. Dengan begitu:

- `savings_records` tetap append-only dan hanya berisi transaksi yang sah. Rumus saldo (`SUM()`) tidak berubah sama sekali.
- Seluruh aturan yang sudah teruji di Fase 3 (status ACTIVE, WAJIB tidak bisa ditarik, saldo cukup, row locking pada `Member`, audit atomik) dipakai ulang saat persetujuan, bukan ditulis ulang.

**Keputusan 2: endpoint petugas lama tetap ada.**
`POST /savings/deposit` dan `POST /savings/withdraw` (dengan `member_id`, permission `savings.deposit`/`savings.withdraw`) tidak diubah. Itu jalur "setoran di loket": petugas sendiri yang mencatat dan bertanggung jawab (dicatat di audit sebagai aktor). Aturan baru hanya berlaku untuk transaksi yang **diinisiasi anggota**.

**Keputusan 3: ini mengangkat satu item dari daftar "ditunda".**
Fase 3 bagian 3 dan Fase 3.2 bagian 6 menunda *dual-approval*. Fase ini mengerjakan **sebagian kecilnya saja**, yaitu pola *maker-checker* untuk transaksi yang dibuat anggota. Dual-approval berjenjang (dua petugas, batas nominal, dsb.) tetap ditunda.

**Keputusan 4: tidak ada kolom "disetujui_oleh" di tabel `members`.**
Siapa yang menyetujui, menolak, atau menghapus anggota sudah (dan akan) tercatat di `audit_logs`. Menyalin informasi yang sama ke kolom `members` menciptakan dua sumber kebenaran yang bisa tidak sinkron (melanggar DRY). Yang kita bangun adalah **cara membaca** audit log lewat API, bukan kolom duplikat.

Prinsip yang tetap dipegang dari fase sebelumnya: semua error bisnis memakai `AppError` (status 400, kecuali yang memang ditetapkan lain), router tidak pernah memanggil repository langsung, **service yang memegang `commit()`/`rollback()`**, repository hanya `flush()`, nominal selalu `Decimal`, route statis didaftarkan **sebelum** route dinamis (pelajaran Fase 3.3 bagian 1.2), dan tidak menambah kerumitan yang belum terbukti dibutuhkan.

---

## 1. Prasyarat

- [ ] Fase 1 s/d Fase 3.3 selesai dan seluruh test hijau (target Fase 3.3: 41 lulus).
- [ ] Fase 4 (frontend) boleh sudah berjalan. Fase ini hanya menyentuh `app/`, tidak mengubah kode `frontend/` (lihat bagian 9).
- [ ] Git bersih, kondisi Fase 3.3 sudah di-commit sebagai titik aman.
- [ ] Periksa isi tabel `permissions` dan `roles` di database aktual sebelum menulis migration:

```sql
SELECT id, code FROM permissions ORDER BY id;
SELECT id, code FROM roles ORDER BY id;
```

Hasil yang diharapkan: permission `members.view_pending`, `members.approve`, `members.reject` (id 1–3), `savings.view_own`, `savings.view_all`, `savings.deposit`, `savings.withdraw` (id 4–7), `members.view_all`, `members.delete` (id 8–9), dan role `SUPERADMIN`, `ANGGOTA`. Kalau ada yang tidak ada, selesaikan fase yang bersangkutan dulu.

## 2. Cakupan

### Termasuk

- Migration seed `savings.view_own` → `ANGGOTA` (menggantikan SQL manual Fase 4).
- Tabel `savings_requests`, enum `RequestStatus`, model, repository, service.
- Endpoint anggota: `POST /savings/deposit/me`, `POST /savings/withdraw/me`, `GET /savings/requests/me`.
- Endpoint petugas: `GET /savings/requests/pending`, `POST /savings/requests/{id}/approve`, `POST /savings/requests/{id}/reject`.
- Permission baru dan pembagiannya ke role.
- Refactor kecil `savings_service` (memisahkan "inti transaksi" dari "commit") agar persetujuan tetap atomik.
- Kelengkapan audit log anggota: `REGISTER`, `APPROVE`, `REJECT`, `SOFT_DELETE` (memastikan `actor_user_id` benar-benar tercatat).
- Endpoint baca audit log: `GET /audit-logs` (filter + paginasi) dengan nama pelaku.
- Test unit, integration, API, dan concurrency untuk semua hal di atas.

### Tidak termasuk, sengaja ditunda (YAGNI)

| Item | Alasan ditunda |
| --- | --- |
| Anggota membatalkan pengajuannya sendiri | Belum ada kebutuhan nyata. Petugas bisa menolak. |
| Pemesanan (reservasi) saldo untuk pengajuan tarik yang masih PENDING | Pengecekan saldo yang sah dilakukan saat persetujuan, dengan row lock. Cukup untuk mencegah saldo minus. |
| Kedaluwarsa otomatis pengajuan, notifikasi, background job | Fitur pendukung, bukan integritas data. |
| Persetujuan berjenjang / batas nominal | Dual-approval penuh tetap ditunda sesuai Fase 3. |
| Trigger database yang melarang `UPDATE`/`DELETE` pada `audit_logs` | Cukup dijaga di level aplikasi (tidak ada endpoint ubah/hapus). Dicatat sebagai opsi hardening. |
| Audit login sukses/gagal | Butuh desain rate limiting/sesi (ditunda sejak Fase 2A). |
| Audit pembuatan SUPERADMIN lewat script | `audit_logs.user_id` wajib terisi, sedangkan script bootstrap belum punya aktor. |

---

## 3. Langkah 1 — Seed `savings.view_own` untuk `ANGGOTA` sebagai migration resmi

### Kenapa harus migration, bukan SQL manual

SQL di Fase 4 hanya mengubah **data** di satu database uji. Setiap database baru (laptop lain, container test, produksi) akan kembali tanpa izin itu. Kuncinya: perubahan data referensi RBAC adalah bagian dari skema aplikasi, sama seperti seed role/permission di Fase 2A dan Fase 3 Langkah 2. Karena itu tempatnya di Alembic.

### Kenapa memakai `SELECT ... WHERE code = ...`, bukan angka id

Query asli kamu sudah benar memakai `code`, bukan id yang di-hardcode. Itu dipertahankan, karena id bisa berbeda antar database. Satu tambahan: **gagal dengan lantang** kalau role atau permission-nya tidak ada. Versi SQL mentah akan diam-diam menyisipkan 0 baris tanpa error (sudah diperingatkan di Fase 4), dan itu persis jenis kegagalan sunyi yang paling sulit dilacak.

```bash
alembic revision -m "seed savings.view_own for ANGGOTA"
```

```python
# alembic/versions/xxxx_seed_savings_view_own_for_anggota.py
import sqlalchemy as sa
from alembic import op


def upgrade() -> None:
    conn = op.get_bind()
    found = conn.execute(sa.text(
        "SELECT "
        "(SELECT COUNT(*) FROM roles WHERE code = 'ANGGOTA') AS role_count, "
        "(SELECT COUNT(*) FROM permissions WHERE code = 'savings.view_own') AS perm_count"
    )).one()
    if not found.role_count or not found.perm_count:
        raise RuntimeError(
            "Role ANGGOTA atau permission savings.view_own belum ada. "
            "Jalankan migration RBAC (Fase 2A) dan permission savings (Fase 3 Langkah 2) lebih dulu."
        )

    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r, permissions p
        WHERE r.code = 'ANGGOTA' AND p.code = 'savings.view_own'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions
        WHERE role_id = (SELECT id FROM roles WHERE code = 'ANGGOTA')
          AND permission_id = (SELECT id FROM permissions WHERE code = 'savings.view_own')
    """)
```

> **Aman untuk database yang sudah kamu isi manual:** `ON CONFLICT DO NOTHING` membuat migration ini tidak error walaupun baris itu sudah ada dari SQL Fase 4.
>
> **Dampak ke dokumen lain:** setelah migration ini ada, langkah 4 di Fase 4 bagian 6 (SQL manual) **dihapus**. Lihat bagian 9.

**Checklist verifikasi:**
- [ ] `alembic upgrade head` berjalan tanpa error di database dev dan di database kosong (`docker compose -f docker-compose.test.yml down -v` lalu jalankan suite).
- [ ] Query ini mengembalikan 1 baris:

```sql
SELECT r.code, p.code FROM role_permissions rp
JOIN roles r ON r.id = rp.role_id JOIN permissions p ON p.id = rp.permission_id
WHERE r.code = 'ANGGOTA' AND p.code = 'savings.view_own';
```

- [ ] Anggota biasa (tanpa SQL manual) bisa memanggil `GET /savings/balance/me` dan `GET /savings/history/me` → `200`.

---

## 4. Langkah 2 — Enum, exception, model, dan migration tabel `savings_requests`

### 4.1 Enum baru

```python
# app/models/enums.py — tambahan
class RequestStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
```

Alasan memakai `Enum`, bukan tabel master: himpunan status ini tertutup dan ditentukan oleh alur kode, bukan oleh organisasi (aturan praktis dari Fase 2 bagian 2, sama seperti `MemberStatus`).

### 4.2 Exception baru

```python
# app/core/exceptions.py — tambahan (semua mewarisi status_code 400 dari AppError)
class SavingsRequestNotFoundError(AppError):
    pass

class SavingsRequestAlreadyProcessedError(AppError):
    pass

class SelfApprovalNotAllowedError(AppError):
    pass
```

`SelfApprovalNotAllowedError` menegakkan prinsip *maker-checker*: **orang yang mengajukan tidak boleh sekaligus menyetujui pengajuannya sendiri**. Ini relevan karena satu orang bisa saja anggota sekaligus petugas.

### 4.3 Model

```python
# app/models/savings_request.py
from sqlalchemy import Column, Integer, Numeric, DateTime, ForeignKey, String, CheckConstraint
from sqlalchemy import Enum as SQLEnum
from sqlalchemy.sql import func
from app.core.database import Base
from app.models.enums import SavingsType, TransactionType, RequestStatus


class SavingsRequest(Base):
    __tablename__ = "savings_requests"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_savings_requests_amount_positive"),
    )

    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    savings_type = Column(SQLEnum(SavingsType, name="savings_type_enum"), nullable=False)
    transaction_type = Column(SQLEnum(TransactionType, name="transaction_type_enum"), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    status = Column(SQLEnum(RequestStatus, name="request_status_enum"), nullable=False, default=RequestStatus.PENDING)

    requested_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    processed_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    processed_at = Column(DateTime(timezone=True), nullable=True)
    reject_reason = Column(String(255), nullable=True)
    savings_record_id = Column(Integer, ForeignKey("savings_records.id"), nullable=True)

    created_at = Column(DateTime(timezone=True), server_default=func.now())
```

Kolom `savings_record_id` menghubungkan pengajuan yang disetujui ke transaksi yang dihasilkannya, sehingga jejaknya bisa ditelusuri dua arah.

**Wajib:** tambahkan `from app.models.savings_request import SavingsRequest` di `alembic/env.py` (aturan yang sama sejak Fase 1: model yang tidak di-import tidak dikenali Alembic).

### 4.4 Migration (ditulis manual)

```bash
alembic revision -m "create savings_requests"
```

```python
# alembic/versions/xxxx_create_savings_requests.py
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


def upgrade() -> None:
    request_status = postgresql.ENUM("PENDING", "APPROVED", "REJECTED", name="request_status_enum")
    request_status.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "savings_requests",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("member_id", sa.Integer, sa.ForeignKey("members.id"), nullable=False),
        # savings_type_enum & transaction_type_enum SUDAH ada (Fase 1.5) -> create_type=False
        sa.Column("savings_type", postgresql.ENUM(name="savings_type_enum", create_type=False), nullable=False),
        sa.Column("transaction_type", postgresql.ENUM(name="transaction_type_enum", create_type=False), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("status", postgresql.ENUM(name="request_status_enum", create_type=False),
                  nullable=False, server_default="PENDING"),
        sa.Column("requested_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("processed_by_user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reject_reason", sa.String(255), nullable=True),
        sa.Column("savings_record_id", sa.Integer, sa.ForeignKey("savings_records.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.CheckConstraint("amount > 0", name="ck_savings_requests_amount_positive"),
    )
    op.create_index("ix_savings_requests_member_id", "savings_requests", ["member_id"])
    op.create_index("ix_savings_requests_status_created", "savings_requests", ["status", "created_at"])


def downgrade() -> None:
    op.drop_table("savings_requests")
    postgresql.ENUM(name="request_status_enum").drop(op.get_bind(), checkfirst=True)
```

Dua hal yang perlu dipahami, bukan sekadar disalin:

- **`create_type=False`** pada dua enum lama adalah kunci. Tanpa itu SQLAlchemy mencoba `CREATE TYPE savings_type_enum` lagi dan migration gagal dengan "type already exists". Enum `request_status_enum` baru, jadi dibuat eksplisit lewat `.create(..., checkfirst=True)`.
- Index komposit `(status, created_at)` melayani query yang paling sering dipakai: "tampilkan pengajuan PENDING, terlama dulu".

**Checklist verifikasi:**
- [ ] `alembic upgrade head` sukses; tabel `savings_requests` terlihat di Table Editor.
- [ ] `alembic downgrade -1` lalu `alembic upgrade head` sukses (migration bisa dibalik).

---

## 5. Langkah 3 — Permission baru

Permission mengikuti pola penamaan yang sudah ada (`*.view_own` / `*.view_all`):

| Permission | Diberikan ke | Kegunaan |
| --- | --- | --- |
| `savings.deposit_own` | `ANGGOTA` | Mengajukan setoran atas rekening sendiri |
| `savings.withdraw_own` | `ANGGOTA` | Mengajukan penarikan atas rekening sendiri |
| `savings.view_requests` | `SUPERADMIN` | Melihat antrean pengajuan |
| `savings.approve` | `SUPERADMIN` | Menyetujui pengajuan |
| `savings.reject` | `SUPERADMIN` | Menolak pengajuan |
| `audit.view` | `SUPERADMIN` | Membaca audit log |

`SUPERADMIN` sengaja **tidak** diberi `*_own`: akun petugas bukan rekening anggota. Permission `savings.deposit`/`savings.withdraw` (jalur petugas dengan `member_id`) **tidak** diberikan ke `ANGGOTA`, sehingga anggota tetap tidak bisa menarget akun lain.

### Perhatian: urutan sequence id

Migration Fase 2A dan Fase 3 menyisipkan permission dengan **id eksplisit** (1–9). `INSERT` dengan id eksplisit tidak memajukan sequence `permissions_id_seq`. Kalau sekarang kita `INSERT` tanpa id, PostgreSQL akan mencoba id `1` lagi dan gagal dengan *duplicate key*. Karena itu migration ini memajukan sequence dulu (`setval`), lalu menyisipkan tanpa hardcode id. Cara ini juga menghilangkan kebutuhan menebak "id berikutnya" setiap kali menambah permission.

```bash
alembic revision -m "add savings request and audit permissions"
```

```python
# alembic/versions/xxxx_add_savings_request_and_audit_permissions.py
import sqlalchemy as sa
from alembic import op

NEW_PERMISSIONS = [
    ("savings.deposit_own", "Mengajukan setoran atas rekening sendiri"),
    ("savings.withdraw_own", "Mengajukan penarikan atas rekening sendiri"),
    ("savings.view_requests", "Melihat antrean pengajuan transaksi simpanan"),
    ("savings.approve", "Menyetujui pengajuan transaksi simpanan"),
    ("savings.reject", "Menolak pengajuan transaksi simpanan"),
    ("audit.view", "Melihat audit log"),
]

GRANTS = {
    "ANGGOTA": ["savings.deposit_own", "savings.withdraw_own"],
    "SUPERADMIN": ["savings.view_requests", "savings.approve", "savings.reject", "audit.view"],
}


def upgrade() -> None:
    # Majukan sequence supaya INSERT tanpa id tidak bentrok dengan id eksplisit migration lama.
    op.execute(
        "SELECT setval(pg_get_serial_sequence('permissions', 'id'), "
        "(SELECT COALESCE(MAX(id), 1) FROM permissions))"
    )

    conn = op.get_bind()
    for code, name in NEW_PERMISSIONS:
        conn.execute(
            sa.text("INSERT INTO permissions (code, name) VALUES (:code, :name) ON CONFLICT (code) DO NOTHING"),
            {"code": code, "name": name},
        )
    for role_code, perm_codes in GRANTS.items():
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
    codes = [code for code, _ in NEW_PERMISSIONS]
    conn.execute(
        sa.text("DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code = ANY(:codes))"),
        {"codes": codes},
    )
    conn.execute(sa.text("DELETE FROM permissions WHERE code = ANY(:codes)"), {"codes": codes})
```

**Checklist verifikasi:**
- [ ] `SELECT code FROM permissions ORDER BY id;` menampilkan 6 kode baru.
- [ ] `ANGGOTA` memiliki `savings.view_own`, `savings.deposit_own`, `savings.withdraw_own`. `SUPERADMIN` memiliki empat permission baru di atas ditambah yang lama.
- [ ] `ANGGOTA` **tidak** memiliki `savings.deposit`, `savings.withdraw`, `savings.approve`.

---

## 6. Langkah 4 — Refactor `savings_service`: pisahkan "inti transaksi" dari "commit"

### Masalah yang harus dipecahkan

Persetujuan pengajuan harus melakukan **tiga hal dalam satu transaksi**: (1) menulis `savings_records` + audit transaksi, (2) mengubah status pengajuan, (3) menulis audit persetujuan. Fungsi `deposit()` dan `withdraw()` dari Fase 3 sudah menjalankan `commit()` sendiri di akhir. Kalau persetujuan memanggilnya apa adanya, hasilnya dua commit terpisah: transaksi bisa sudah tercatat sementara status pengajuan gagal berubah (atau sebaliknya). Itu pelanggaran atomisitas yang sudah kita hindari sejak Fase 2A.

### Solusi: ekstrak inti tanpa commit, bungkus ulang dengan commit

`deposit()` dan `withdraw()` **perilakunya tidak berubah** (test Fase 3.1 harus tetap hijau tanpa diubah). Isinya dipindah ke fungsi inti `apply_deposit` / `apply_withdrawal` yang hanya `flush()`. Pemanggil yang memutuskan kapan `commit()`.

```python
# app/services/savings_service.py — diubah
from decimal import Decimal
from app.core.exceptions import (
    MemberNotActiveError, WithdrawalNotAllowedError, InsufficientBalanceError,
)
from app.models.enums import SavingsType, TransactionType, MemberStatus
from app.models.savings import SavingsRecord
from app.repositories import member_repository, savings_repository, audit_log_repository


def _audit_payload(member_id: int, savings_type: SavingsType, amount: Decimal, request_id: int | None) -> dict:
    payload = {"member_id": member_id, "savings_type": savings_type.value, "amount": str(amount)}
    if request_id is not None:
        payload["request_id"] = request_id   # jejak: transaksi ini berasal dari pengajuan mana
    return payload


def apply_deposit(db, member_id: int, savings_type: SavingsType, amount: Decimal,
                  actor_user_id: int, request_id: int | None = None) -> SavingsRecord:
    """Inti setoran. TIDAK commit — pemanggil wajib commit/rollback."""
    savings_type = SavingsType(savings_type)
    member = member_repository.get_active_member(db, member_id)
    if member is None:
        raise MemberNotActiveError("Anggota tidak aktif atau tidak ditemukan")

    record = SavingsRecord(member_id=member.id, savings_type=savings_type,
                           transaction_type=TransactionType.DEPOSIT, amount=amount)
    db.add(record)
    db.flush()
    audit_log_repository.create(
        db, user_id=actor_user_id, action="DEPOSIT", entity="savings_record", entity_id=record.id,
        new_value=_audit_payload(member.id, savings_type, amount, request_id),
    )
    return record


def apply_withdrawal(db, member_id: int, savings_type: SavingsType, amount: Decimal,
                     actor_user_id: int, request_id: int | None = None) -> SavingsRecord:
    """Inti penarikan (lock Member -> validasi -> insert). TIDAK commit."""
    savings_type = SavingsType(savings_type)
    member = member_repository.get_by_id_for_update(db, member_id)
    if member is None or member.status != MemberStatus.ACTIVE or member.deleted_at is not None:
        raise MemberNotActiveError("Anggota tidak aktif atau tidak ditemukan")
    if savings_type == SavingsType.WAJIB:
        raise WithdrawalNotAllowedError("Simpanan wajib tidak bisa ditarik")

    balance = savings_repository.get_balance(db, member.id, savings_type)
    if amount > balance:
        raise InsufficientBalanceError("Saldo tidak mencukupi")

    record = SavingsRecord(member_id=member.id, savings_type=savings_type,
                           transaction_type=TransactionType.WITHDRAWAL, amount=amount)
    db.add(record)
    db.flush()
    audit_log_repository.create(
        db, user_id=actor_user_id, action="WITHDRAWAL", entity="savings_record", entity_id=record.id,
        new_value=_audit_payload(member.id, savings_type, amount, request_id),
    )
    return record


def deposit(db, member_id: int, savings_type: SavingsType, amount: Decimal, actor_user_id: int) -> SavingsRecord:
    try:
        record = apply_deposit(db, member_id, savings_type, amount, actor_user_id)
        db.commit()
        db.refresh(record)
        return record
    except Exception:
        db.rollback()
        raise


def withdraw(db, member_id: int, savings_type: SavingsType, amount: Decimal, actor_user_id: int) -> SavingsRecord:
    try:
        record = apply_withdrawal(db, member_id, savings_type, amount, actor_user_id)
        db.commit()
        db.refresh(record)
        return record
    except Exception:
        db.rollback()
        raise
```

Fungsi `get_own_balance`, `get_member_balance`, `get_history` dari Fase 3 **tidak disentuh**.

**Kenapa test Fase 3.1 tetap hijau:** test unit melakukan `monkeypatch` pada `service.member_repository.*`, `service.savings_repository.get_balance`, dan `service.audit_log_repository.create`. Semuanya tetap dirujuk lewat namespace modul `savings_service`, jadi patch tetap berlaku. Satu-satunya perubahan di payload audit adalah kunci `request_id` yang **hanya muncul bila ada** (assert lama seperti `log.new_value['amount'] == '25000'` tetap lolos).

**Checklist verifikasi:**
- [ ] Jalankan seluruh suite sekarang, **sebelum** menambah fitur apa pun. Harus tetap 41 lulus. Kalau ada yang merah, perbaiki refactor ini dulu (jangan lanjut).
- [ ] Commit terpisah: "refactor: pisahkan inti transaksi simpanan dari commit".

---

## 7. Langkah 5 — Repository, schema, dan service pengajuan

### 7.1 Repository

```python
# app/repositories/savings_request_repository.py
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.enums import RequestStatus
from app.models.savings_request import SavingsRequest


def create(db: Session, request: SavingsRequest) -> SavingsRequest:
    db.add(request)
    db.flush()          # TIDAK commit; service yang memegang transaksi
    return request


def get_by_id_for_update(db: Session, request_id: int) -> SavingsRequest | None:
    stmt = select(SavingsRequest).where(SavingsRequest.id == request_id).with_for_update()
    return db.execute(stmt).scalar_one_or_none()


def list_by_status(db: Session, status: RequestStatus, skip: int = 0, limit: int = 20) -> tuple[list[SavingsRequest], int]:
    query = db.query(SavingsRequest).filter(SavingsRequest.status == status)
    total = query.count()
    items = query.order_by(SavingsRequest.created_at.asc(), SavingsRequest.id.asc()).offset(skip).limit(limit).all()
    return items, total


def list_by_member(db: Session, member_id: int, skip: int = 0, limit: int = 20) -> list[SavingsRequest]:
    return (
        db.query(SavingsRequest)
        .filter(SavingsRequest.member_id == member_id)
        .order_by(SavingsRequest.created_at.desc(), SavingsRequest.id.desc())
        .offset(skip).limit(limit).all()
    )
```

Antrean PENDING diurutkan **terlama dulu** (adil: siapa lebih dulu mengajukan, lebih dulu diproses). Riwayat milik anggota diurutkan terbaru dulu.

### 7.2 Schema

Field `amount` dan validator "bilangan bulat Rupiah" (Fase 3.2 Langkah 1) dipindah ke kelas dasar supaya tidak ditulis dua kali (DRY):

```python
# app/schemas/savings.py — diubah/ditambah
from datetime import datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.models.enums import SavingsType, TransactionType, RequestStatus


class SavingsOwnRequest(BaseModel):
    """Body untuk transaksi mandiri: TIDAK ada member_id."""
    savings_type: SavingsType
    amount: Decimal = Field(gt=0)

    @field_validator("amount")
    @classmethod
    def amount_must_be_whole_rupiah(cls, value: Decimal) -> Decimal:
        if value != value.to_integral_value():
            raise ValueError("Nominal harus bilangan bulat (Rupiah tidak memiliki pecahan)")
        return value


class SavingsRequest(SavingsOwnRequest):
    """Body transaksi oleh petugas (jalur lama): menambah member_id."""
    member_id: int


class RejectRequestBody(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class SavingsRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    member_id: int
    savings_type: SavingsType
    transaction_type: TransactionType
    amount: Decimal
    status: RequestStatus
    requested_by_user_id: int
    processed_by_user_id: int | None
    processed_at: datetime | None
    reject_reason: str | None
    created_at: datetime
```

> **Catatan keamanan yang sering terlewat:** Pydantic secara default **mengabaikan** field tambahan. Kalau penyerang mengirim `{"member_id": 99, "savings_type": "SUKARELA", "amount": 1000}` ke `/deposit/me`, `member_id` itu dibuang diam-diam dan tidak pernah terbaca. Perilaku inilah yang dibuktikan oleh test di bagian 11.

### 7.3 Service pengajuan

Dipisah dari `savings_service` agar tiap file punya satu tanggung jawab (SRP). `savings_service` mengurus transaksi, file ini mengurus siklus pengajuan.

```python
# app/services/savings_request_service.py
from datetime import datetime, timezone
from decimal import Decimal
from app.core.exceptions import (
    MemberNotActiveError, WithdrawalNotAllowedError, InsufficientBalanceError,
    SavingsRequestNotFoundError, SavingsRequestAlreadyProcessedError, SelfApprovalNotAllowedError,
)
from app.models.enums import MemberStatus, RequestStatus, SavingsType, TransactionType
from app.models.savings_request import SavingsRequest
from app.repositories import (
    member_repository, savings_repository, savings_request_repository, audit_log_repository,
)
from app.services import savings_service


def create_own_request(db, actor_user_id: int, transaction_type: TransactionType,
                       savings_type: SavingsType, amount: Decimal) -> SavingsRequest:
    savings_type = SavingsType(savings_type)
    try:
        # member_id SELALU berasal dari token, tidak pernah dari body
        member = member_repository.get_by_user_id(db, actor_user_id)
        if member is None or member.status != MemberStatus.ACTIVE:
            raise MemberNotActiveError("Keanggotaan Anda belum aktif atau tidak ditemukan")

        if transaction_type == TransactionType.WITHDRAWAL:
            # Fail-fast demi pengalaman pengguna. BUKAN pengecekan yang sah:
            # pengecekan sah (dengan row lock) terjadi saat petugas menyetujui.
            if savings_type == SavingsType.WAJIB:
                raise WithdrawalNotAllowedError("Simpanan wajib tidak bisa ditarik")
            if amount > savings_repository.get_balance(db, member.id, savings_type):
                raise InsufficientBalanceError("Saldo tidak mencukupi")

        request = savings_request_repository.create(db, SavingsRequest(
            member_id=member.id, savings_type=savings_type, transaction_type=transaction_type,
            amount=amount, status=RequestStatus.PENDING, requested_by_user_id=actor_user_id,
        ))
        audit_log_repository.create(
            db, user_id=actor_user_id, action=f"REQUEST_{transaction_type.value}",
            entity="savings_request", entity_id=request.id,
            new_value={"member_id": member.id, "savings_type": savings_type.value,
                       "amount": str(amount), "status": RequestStatus.PENDING.value},
        )
        db.commit()
        db.refresh(request)
        return request
    except Exception:
        db.rollback()
        raise


def approve_request(db, request_id: int, actor_user_id: int) -> SavingsRequest:
    try:
        # Urutan lock SELALU: savings_requests -> members. Jangan dibalik di tempat lain (cegah deadlock).
        request = savings_request_repository.get_by_id_for_update(db, request_id)
        if request is None:
            raise SavingsRequestNotFoundError("Pengajuan tidak ditemukan")
        if request.status != RequestStatus.PENDING:
            raise SavingsRequestAlreadyProcessedError("Pengajuan ini sudah diproses sebelumnya")
        if request.requested_by_user_id == actor_user_id:
            raise SelfApprovalNotAllowedError("Anda tidak boleh menyetujui pengajuan Anda sendiri")

        # Memakai ulang SELURUH aturan Fase 3 (status ACTIVE, WAJIB, saldo, row lock Member, audit transaksi)
        if request.transaction_type == TransactionType.DEPOSIT:
            record = savings_service.apply_deposit(
                db, request.member_id, request.savings_type, request.amount,
                actor_user_id, request_id=request.id)
        else:
            record = savings_service.apply_withdrawal(
                db, request.member_id, request.savings_type, request.amount,
                actor_user_id, request_id=request.id)

        request.status = RequestStatus.APPROVED
        request.processed_by_user_id = actor_user_id
        request.processed_at = datetime.now(timezone.utc)
        request.savings_record_id = record.id
        db.flush()

        audit_log_repository.create(
            db, user_id=actor_user_id, action="APPROVE_REQUEST",
            entity="savings_request", entity_id=request.id,
            old_value={"status": RequestStatus.PENDING.value},
            new_value={"status": RequestStatus.APPROVED.value, "savings_record_id": record.id},
        )
        db.commit()
        db.refresh(request)
        return request
    except Exception:
        db.rollback()
        raise


def reject_request(db, request_id: int, actor_user_id: int, reason: str | None = None) -> SavingsRequest:
    try:
        request = savings_request_repository.get_by_id_for_update(db, request_id)
        if request is None:
            raise SavingsRequestNotFoundError("Pengajuan tidak ditemukan")
        if request.status != RequestStatus.PENDING:
            raise SavingsRequestAlreadyProcessedError("Pengajuan ini sudah diproses sebelumnya")

        request.status = RequestStatus.REJECTED
        request.processed_by_user_id = actor_user_id
        request.processed_at = datetime.now(timezone.utc)
        request.reject_reason = reason
        db.flush()

        audit_log_repository.create(
            db, user_id=actor_user_id, action="REJECT_REQUEST",
            entity="savings_request", entity_id=request.id,
            old_value={"status": RequestStatus.PENDING.value},
            new_value={"status": RequestStatus.REJECTED.value, "reason": reason},
        )
        db.commit()
        db.refresh(request)
        return request
    except Exception:
        db.rollback()
        raise


def list_pending(db, skip: int, limit: int):
    return savings_request_repository.list_by_status(db, RequestStatus.PENDING, skip, limit)


def list_own_requests(db, actor_user_id: int, skip: int, limit: int):
    member = member_repository.get_by_user_id(db, actor_user_id)
    if member is None:
        raise MemberNotActiveError("Anggota tidak ditemukan untuk akun ini")
    return savings_request_repository.list_by_member(db, member.id, skip, limit)
```

### Perilaku penting yang disengaja

- **Persetujuan gagal ≠ pengajuan hilang.** Kalau saat disetujui ternyata saldo sudah tidak cukup (misalnya ada penarikan lain di antaranya), `apply_withdrawal` melempar `InsufficientBalanceError`, seluruh transaksi di-rollback, dan pengajuan **tetap `PENDING`**. Petugas melihat pesan errornya lalu bisa menolak dengan alasan. Tidak ada keadaan setengah jadi.
- **Dua petugas menekan "setujui" bersamaan:** `get_by_id_for_update` mengunci baris pengajuan. Petugas kedua menunggu, lalu melihat status sudah `APPROVED` dan mendapat `SavingsRequestAlreadyProcessedError`. Tidak mungkin ada dua transaksi dari satu pengajuan.
- **Dua audit untuk satu persetujuan itu benar:** `DEPOSIT`/`WITHDRAWAL` (peristiwa uang, aktor = petugas) dan `APPROVE_REQUEST` (peristiwa keputusan). Pengaju asli terlihat dari `REQUEST_*` dan kolom `requested_by_user_id`.

---

## 8. Langkah 6 — Router: endpoint anggota dan petugas

Tambahkan di `app/routers/savings.py`. Perhatikan urutan: **route statis lebih dulu**, route berparameter belakangan.

```python
# app/routers/savings.py — tambahan
from fastapi import Query
from app.models.enums import TransactionType
from app.schemas.savings import (
    SavingsOwnRequest, SavingsRequestOut, RejectRequestBody,
)
from app.services import savings_request_service


# ---------- Anggota (identitas dari token, tanpa member_id) ----------
@router.post("/deposit/me", response_model=SavingsRequestOut, status_code=202)
def deposit_me(
    data: SavingsOwnRequest,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.deposit_own")),
):
    return savings_request_service.create_own_request(
        db, actor_id, TransactionType.DEPOSIT, data.savings_type, data.amount)


@router.post("/withdraw/me", response_model=SavingsRequestOut, status_code=202)
def withdraw_me(
    data: SavingsOwnRequest,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.withdraw_own")),
):
    return savings_request_service.create_own_request(
        db, actor_id, TransactionType.WITHDRAWAL, data.savings_type, data.amount)


@router.get("/requests/me", response_model=list[SavingsRequestOut])
def my_requests(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.view_own")),
):
    return savings_request_service.list_own_requests(db, actor_id, skip, limit)


# ---------- Petugas ----------
@router.get("/requests/pending", response_model=list[SavingsRequestOut])
def pending_requests(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.view_requests")),
):
    items, _total = savings_request_service.list_pending(db, skip, limit)
    return items


@router.post("/requests/{request_id}/approve", response_model=SavingsRequestOut)
def approve_request(
    request_id: int,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.approve")),
):
    return savings_request_service.approve_request(db, request_id, actor_user_id=actor_id)


@router.post("/requests/{request_id}/reject", response_model=SavingsRequestOut)
def reject_request(
    request_id: int,
    body: RejectRequestBody | None = None,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("savings.reject")),
):
    reason = body.reason if body else None
    return savings_request_service.reject_request(db, request_id, actor_user_id=actor_id, reason=reason)
```

Tidak ada `try/except` di router mana pun. Seluruh `AppError` ditangani handler terpusat (Fase 3 Langkah 10, Fase 3.2 Langkah 2).

**Kenapa dua endpoint `/me` terpisah dari jalur petugas:** alasannya sama dengan `/balance/me` vs `/balance/{member_id}` di Fase 3. Permission yang dicek (`*_own` vs permission petugas) tidak bisa tertukar lewat satu parameter, dan **tidak ada jalur kode** tempat anggota bisa menyebut `member_id` orang lain, sehingga serangan IDOR secara struktur tidak mungkin dilakukan.

**Checklist verifikasi (manual lewat `/docs`):**
- [ ] Login sebagai anggota ACTIVE → `POST /savings/deposit/me` `{"savings_type":"SUKARELA","amount":50000}` → `202`, `status: PENDING`. Saldo (`/balance/me`) **belum** berubah.
- [ ] Login sebagai SUPERADMIN → `GET /savings/requests/pending` menampilkan pengajuan tadi → approve → `200`, `APPROVED`. Saldo anggota sekarang `50000`.
- [ ] `POST /savings/deposit` (jalur lama dengan `member_id`) memakai token anggota → `403`.

---

## 9. Langkah 7 — Kelengkapan audit log anggota & endpoint pembacaan

### 9.1 Kondisi saat ini

| Peristiwa | Tercatat di audit? | Sumber |
| --- | --- | --- |
| Approve anggota | Ya | Fase 2A Langkah 8 |
| Reject anggota | Ya | Fase 2A Langkah 8 ("pola sama") |
| Pendaftaran anggota | **Belum** | `register_member` tidak menulis audit |
| Hapus (soft delete) anggota | **Tidak pasti** | Fase 2.1 memanggil `soft_delete_member(db, id)` **tanpa** `actor_user_id`; Fase 3.3 sudah mencatat ini sebagai saran lanjutan yang belum tercatat dikerjakan |
| Setor/tarik, pengajuan transaksi | Ya (Fase 3) / Ya (fase ini) | — |
| **Cara membaca audit log lewat API** | **Belum ada** | — |

Poin terakhir adalah inti kebutuhanmu: data audit mungkin sudah ada, tetapi "siapa yang menyetujui/menolak/menghapus" hanya bisa dijawab dengan membuka database langsung.

> **Periksa dulu kode aktualmu** (jangan percaya dokumen ini begitu saja, dokumen hanya mencerminkan rencana):
>
> ```powershell
> Get-ChildItem -Recurse -Path app -Filter *.py | Select-String "audit_log_repository.create"
> Get-ChildItem -Recurse -Path app -Filter *.py | Select-String "def soft_delete_member"
> ```
>
> Pastikan `approve_member`, `reject_member`, **dan** `soft_delete_member` memanggil `audit_log_repository.create(...)` dengan `user_id=actor_user_id`.

### 9.2 `soft_delete_member`: `actor_user_id` wajib, audit atomik

```python
# app/services/member_service.py — soft_delete_member diubah
from datetime import datetime, timezone
from app.core.exceptions import MemberNotFoundError
from app.repositories import member_repository, audit_log_repository


def soft_delete_member(db: Session, member_id: int, actor_user_id: int) -> Member:
    try:
        member = member_repository.get_by_id(db, member_id)   # sudah memfilter deleted_at IS NULL
        if member is None:
            raise MemberNotFoundError("Anggota tidak ditemukan")

        member.deleted_at = datetime.now(timezone.utc)
        db.flush()
        audit_log_repository.create(
            db, user_id=actor_user_id, action="SOFT_DELETE", entity="member", entity_id=member.id,
            old_value={"deleted_at": None},
            new_value={"deleted_at": member.deleted_at.isoformat(), "status": member.status.value},
        )
        db.commit()
        db.refresh(member)
        return member
    except Exception:
        db.rollback()
        raise
```

`actor_user_id` dibuat **wajib** (tanpa default). Ini sengaja: dengan default `None`, pemanggil yang lupa mengirimnya akan menghasilkan baris audit tanpa pelaku, atau error yang membingungkan. Parameter wajib membuat Python langsung menolak pemanggilan yang salah.

**Dampak ke test lama:** `tests/integration/test_soft_delete.py` (Fase 2.1 bagian 12) memanggil `soft_delete_member(db_session, member.id)`. Ubah menjadi `soft_delete_member(db_session, member.id, actor_user_id=actor.id)` dengan `actor = create_user(...)`. Ini perubahan test yang **sah**, sebab kontrak fungsinya memang berubah (pelajaran Fase 3.3: cari semua pemakai, termasuk di `tests/`, setiap kali signature berubah).

Contoh hasil akhir (`tests/integration/test_soft_delete.py`), memakai `db_session` seperti test biasa, dengan tambahan assert audit:

```python
from app.models.audit_log import AuditLog
from app.models.member import Member
from app.services.member_service import soft_delete_member, list_members
from tests.factories.user_factory import create_user
from tests.factories.member_factory import create_pending_member


@pytest.mark.integration
def test_soft_delete_keeps_member_row(db_session):
    user = create_user(db_session, username="soft-delete-user")
    member = create_pending_member(db_session, user)
    actor = create_user(db_session, username="soft-delete-actor")

    soft_delete_member(db_session, member.id, actor_user_id=actor.id)

    stored = db_session.query(Member).filter(Member.id == member.id).one()
    assert stored.deleted_at is not None

    log = db_session.query(AuditLog).filter(
        AuditLog.action == "SOFT_DELETE", AuditLog.entity_id == member.id
    ).one()
    assert log.user_id == actor.id


@pytest.mark.integration
def test_deleted_member_is_excluded_from_list(db_session):
    active_user = create_user(db_session, username="visible-member-user")
    deleted_user = create_user(db_session, username="deleted-member-user")
    actor = create_user(db_session, username="soft-delete-actor-2")

    visible = create_pending_member(db_session, active_user)
    hidden = create_pending_member(db_session, deleted_user)
    db_session.flush()

    soft_delete_member(db_session, hidden.id, actor_user_id=actor.id)

    results, _ = list_members(db_session)
    result_ids = {item.id for item in results}
    assert visible.id in result_ids
    assert hidden.id not in result_ids
```

Test biasa tetap memakai `db_session` (isolasi lewat rollback). `SessionLocal()` hanya dipakai di test concurrency (bagian 11.4).

### 9.3 `register_member`: catat pendaftaran

Tambahkan satu pemanggilan audit di dalam transaksi `register_member` yang sudah ada (Fase 3.2 Langkah 6), **sebelum** `db.commit()`:

```python
# app/services/member_service.py — register_member: tambahkan setelah member dibuat, sebelum commit
audit_log_repository.create(
    db, user_id=user.id, action="REGISTER", entity="member", entity_id=member.id,
    new_value={"status": MemberStatus.PENDING.value},
)
```

Aktornya adalah user yang baru dibuat itu sendiri (ia yang mendaftar). Karena berada di transaksi yang sama, pendaftaran gagal = audit ikut batal.

### 9.4 Endpoint baca audit log

```python
# app/repositories/audit_log_repository.py — tambahan
from app.models.audit_log import AuditLog
from app.models.user import User


def list_logs(db: Session, entity: str | None = None, entity_id: int | None = None,
              user_id: int | None = None, action: str | None = None,
              skip: int = 0, limit: int = 20):
    query = db.query(AuditLog, User.username).join(User, User.id == AuditLog.user_id)
    if entity is not None:
        query = query.filter(AuditLog.entity == entity)
    if entity_id is not None:
        query = query.filter(AuditLog.entity_id == entity_id)
    if user_id is not None:
        query = query.filter(AuditLog.user_id == user_id)
    if action is not None:
        query = query.filter(AuditLog.action == action)
    total = query.count()
    rows = (query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
                 .offset(skip).limit(limit).all())
    return rows, total
```

```python
# app/schemas/audit.py
from datetime import datetime
from pydantic import BaseModel


class AuditLogOut(BaseModel):
    id: int
    user_id: int
    actor_username: str
    action: str
    entity: str
    entity_id: int
    old_value: dict | None
    new_value: dict | None
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogOut]
    total: int
    skip: int
    limit: int
```

```python
# app/services/audit_service.py
from app.repositories import audit_log_repository
from app.schemas.audit import AuditLogOut


def list_audit_logs(db, entity, entity_id, user_id, action, skip, limit):
    rows, total = audit_log_repository.list_logs(db, entity, entity_id, user_id, action, skip, limit)
    items = [
        AuditLogOut(
            id=log.id, user_id=log.user_id, actor_username=username, action=log.action,
            entity=log.entity, entity_id=log.entity_id, old_value=log.old_value,
            new_value=log.new_value, created_at=log.created_at,
        )
        for log, username in rows
    ]
    return items, total
```

```python
# app/routers/audit.py
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_permission
from app.schemas.audit import AuditLogListResponse
from app.services import audit_service

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=AuditLogListResponse)
def list_audit_logs(
    entity: str | None = None,
    entity_id: int | None = None,
    user_id: int | None = None,
    action: str | None = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission("audit.view")),
):
    items, total = audit_service.list_audit_logs(db, entity, entity_id, user_id, action, skip, limit)
    return AuditLogListResponse(items=items, total=total, skip=skip, limit=limit)
```

```python
# app/main.py — tambahan
from app.routers import audit
app.include_router(audit.router)
```

### Cara menjawab pertanyaan yang kamu tanyakan

| Pertanyaan | Query |
| --- | --- |
| Siapa yang menyetujui anggota #5? | `GET /audit-logs?entity=member&entity_id=5&action=APPROVE` |
| Seluruh riwayat keputusan atas anggota #5 | `GET /audit-logs?entity=member&entity_id=5` |
| Semua yang dihapus dan siapa yang menghapus | `GET /audit-logs?action=SOFT_DELETE` |
| Apa saja yang dilakukan petugas #2? | `GET /audit-logs?user_id=2` |
| Siapa yang menyetujui pengajuan #12? | `GET /audit-logs?entity=savings_request&entity_id=12` |

### Prinsip audit yang dipegang

- **Append-only di level aplikasi:** tidak ada endpoint, service, maupun repository yang mengubah atau menghapus baris `audit_logs`. Jangan menambahkannya.
- **Atomik:** audit selalu ditulis di transaksi yang sama dengan perubahan datanya (`audit_log_repository.create` tidak pernah `commit`).
- **Tidak menyimpan rahasia:** `old_value`/`new_value` hanya berisi status, nominal, dan id, tidak pernah password, token, atau nomor identitas.
- **Satu sumber kebenaran:** tidak ada kolom `approved_by` di `members` (Keputusan 4).

---

## 10. Struktur File Terkait

| File | Status |
| --- | --- |
| `alembic/versions/xxxx_seed_savings_view_own_for_anggota.py` | Baru |
| `alembic/versions/xxxx_create_savings_requests.py` | Baru |
| `alembic/versions/xxxx_add_savings_request_and_audit_permissions.py` | Baru |
| `alembic/env.py` | Diubah: import `SavingsRequest` |
| `app/models/enums.py` | Diubah: + `RequestStatus` |
| `app/models/savings_request.py` | Baru |
| `app/core/exceptions.py` | Diubah: + 3 exception |
| `app/repositories/savings_request_repository.py` | Baru |
| `app/repositories/audit_log_repository.py` | Diubah: + `list_logs` |
| `app/services/savings_service.py` | Diubah: ekstrak `apply_deposit`/`apply_withdrawal`; `deposit`/`withdraw` membungkusnya |
| `app/services/savings_request_service.py` | Baru |
| `app/services/audit_service.py` | Baru |
| `app/services/member_service.py` | Diubah: `soft_delete_member` wajib `actor_user_id` + audit; `register_member` + audit `REGISTER` |
| `app/schemas/savings.py` | Diubah: `SavingsOwnRequest` sebagai dasar, `SavingsRequestOut`, `RejectRequestBody` |
| `app/schemas/audit.py` | Baru |
| `app/routers/savings.py` | Diubah: 6 endpoint baru |
| `app/routers/audit.py` | Baru |
| `app/main.py` | Diubah: daftarkan `audit.router` |
| `tests/...` | Lihat bagian 11 |

Tidak ada perubahan pada `app/models/savings.py`, `savings_repository.get_balance`, `core/security.py`, maupun logika saldo.

---

## 11. Langkah 8 — Testing

Pakai infrastruktur Fase 2.1/3.1 apa adanya (Docker PostgreSQL, `db_session`, `client`, factory). Karena role `ANGGOTA` dan semua permission di fase ini sekarang berasal dari **migration**, test cukup mengambil role yang sudah ada lewat `get_or_create_role(db, "ANGGOTA")`. Test tidak perlu memberi permission manual untuk anggota, dan itu sekaligus menguji bahwa seed migration benar.

> **Hati-hati `member_number`:** `create_active_member` di Fase 3.1 punya default `member_number='UB2026-001'` dan kolom itu `unique`. Kalau satu test membuat dua anggota, beri `member_number` berbeda lewat argumen.

### 11.1 Helper test

```python
# tests/factories/user_factory.py — tambahan
def create_member_user(db, username, member_number):
    """User + role ANGGOTA (dari seed migration) + Member ACTIVE."""
    from tests.factories.member_factory import create_active_member
    user = create_user(db, username=username)
    assign_role(db, user, get_or_create_role(db, "ANGGOTA"))
    member = create_active_member(db, user, member_number=member_number)
    db.flush()
    return user, member


def create_officer(db, username, *perm_codes):
    user = create_user(db, username=username)
    role = get_or_create_role(db, f"OFFICER_{username.upper()}")
    assign_role(db, user, role)
    for code in perm_codes:
        grant_permission(db, role, get_or_create_permission(db, code))
    db.flush()
    return user
```

### 11.2 Test API — `tests/api/test_savings_requests_api.py`

```python
import pytest
from decimal import Decimal
from app.models.audit_log import AuditLog
from app.models.savings import SavingsRecord
from app.models.enums import SavingsType
from app.repositories import savings_repository
from tests.factories.user_factory import create_member_user, create_officer, make_auth_headers


@pytest.mark.api
def test_member_deposit_me_creates_pending_request_not_a_record(client, db_session):
    user, member = create_member_user(db_session, "req-member-1", "UB2026-101")

    r = client.post("/savings/deposit/me",
                    json={"savings_type": "SUKARELA", "amount": "50000"},
                    headers=make_auth_headers(user))

    assert r.status_code == 202
    body = r.json()
    assert body["status"] == "PENDING"
    assert body["member_id"] == member.id
    # BELUM ada transaksi, saldo belum berubah
    assert db_session.query(SavingsRecord).filter_by(member_id=member.id).count() == 0


@pytest.mark.api
def test_member_cannot_target_other_member_via_body(client, db_session):
    user_a, member_a = create_member_user(db_session, "idor-a", "UB2026-102")
    _user_b, member_b = create_member_user(db_session, "idor-b", "UB2026-103")

    r = client.post("/savings/deposit/me",
                    json={"member_id": member_b.id, "savings_type": "SUKARELA", "amount": "10000"},
                    headers=make_auth_headers(user_a))

    assert r.status_code == 202
    assert r.json()["member_id"] == member_a.id      # member_id di body diabaikan


@pytest.mark.api
def test_member_cannot_use_officer_endpoints(client, db_session):
    user, member = create_member_user(db_session, "no-officer", "UB2026-104")
    headers = make_auth_headers(user)

    assert client.post("/savings/deposit",
                       json={"member_id": member.id, "savings_type": "SUKARELA", "amount": "1000"},
                       headers=headers).status_code == 403
    assert client.get("/savings/requests/pending", headers=headers).status_code == 403


@pytest.mark.api
def test_approve_deposit_request_records_transaction_and_audit(client, db_session):
    user, member = create_member_user(db_session, "appr-member", "UB2026-105")
    officer = create_officer(db_session, "appr-officer", "savings.approve")
    req_id = client.post("/savings/deposit/me",
                         json={"savings_type": "SUKARELA", "amount": "75000"},
                         headers=make_auth_headers(user)).json()["id"]

    r = client.post(f"/savings/requests/{req_id}/approve", headers=make_auth_headers(officer))

    assert r.status_code == 200
    assert r.json()["status"] == "APPROVED"
    assert r.json()["processed_by_user_id"] == officer.id
    assert savings_repository.get_balance(db_session, member.id, SavingsType.SUKARELA) == Decimal("75000")

    actions = {
        (log.action, log.user_id)
        for log in db_session.query(AuditLog).filter(AuditLog.entity.in_(["savings_request", "savings_record"]))
    }
    assert ("REQUEST_DEPOSIT", user.id) in actions
    assert ("DEPOSIT", officer.id) in actions
    assert ("APPROVE_REQUEST", officer.id) in actions


@pytest.mark.api
def test_requester_cannot_approve_own_request(client, db_session):
    from tests.factories.user_factory import get_or_create_permission, grant_permission, get_or_create_role
    user, _member = create_member_user(db_session, "self-appr", "UB2026-106")
    # anggota ini juga diberi izin approve (kasus orang yang merangkap peran)
    role = get_or_create_role(db_session, "ANGGOTA")
    grant_permission(db_session, role, get_or_create_permission(db_session, "savings.approve"))
    db_session.flush()
    headers = make_auth_headers(user)
    req_id = client.post("/savings/deposit/me",
                         json={"savings_type": "SUKARELA", "amount": "5000"}, headers=headers).json()["id"]

    r = client.post(f"/savings/requests/{req_id}/approve", headers=headers)

    assert r.status_code == 400
    assert "sendiri" in r.json()["detail"]
```

> Pada test terakhir, `grant_permission` ke role `ANGGOTA` dilakukan di dalam transaksi test yang di-rollback, jadi tidak mengotori data seed.

### 11.3 Daftar test lain yang wajib ada (ikuti pola yang sama)

**Pengajuan anggota**
- [ ] Anggota `PENDING`/`REJECTED`/soft-deleted mengajukan → `400` (`MemberNotActiveError`).
- [ ] `withdraw/me` jenis `WAJIB` → `400` saat diajukan, tidak ada baris `savings_requests`.
- [ ] `withdraw/me` melebihi saldo → `400` saat diajukan.
- [ ] `amount: 0`, negatif, atau `50000.50` → `422`.
- [ ] Tanpa token → `401`. Token valid tanpa `savings.deposit_own` → `403`.
- [ ] `GET /savings/requests/me` hanya berisi pengajuan milik sendiri.

**Persetujuan**
- [ ] Setujui pengajuan tarik → baris `WITHDRAWAL` tercipta, saldo berkurang.
- [ ] Setujui dua kali → `400` ("sudah diproses"), `savings_records` tetap satu baris.
- [ ] Setujui pengajuan tarik saat saldo sudah tidak cukup → `400`, pengajuan **tetap `PENDING`**, tidak ada `savings_records` maupun audit `APPROVE_REQUEST`.
- [ ] Anggota dihapus (soft delete) sesudah mengajukan, lalu disetujui → `400` (`MemberNotActiveError`), pengajuan tetap `PENDING`.
- [ ] Tolak → status `REJECTED`, `reject_reason` tersimpan, tidak ada `savings_records`, audit `REJECT_REQUEST` ada.
- [ ] ID pengajuan tidak ada → `400` (`SavingsRequestNotFoundError`).
- [ ] Kegagalan penulisan audit saat approve (`monkeypatch` `audit_log_repository.create`) → pengajuan tetap `PENDING` **dan** tidak ada `savings_records` (atomik).

**Audit & anggota**
- [ ] `register_member` menghasilkan audit `REGISTER` dengan `user_id` = user baru.
- [ ] `soft_delete_member` menghasilkan audit `SOFT_DELETE` dengan `user_id` = pelaku; tanpa `actor_user_id` → `TypeError`.
- [ ] `DELETE /members/{id}` via HTTP menghasilkan audit dengan `user_id` = pemanggil (bukan `None`).
- [ ] `GET /audit-logs` tanpa `audit.view` → `403`; dengan izin → daftar berisi `actor_username`; filter `entity`/`entity_id`/`action`/`user_id` berfungsi; `limit=1000` → `422`.

**Migration** (`tests/migration/test_migrations.py`)
- [ ] Tambahkan `savings_requests` ke `expected_tables`.
- [ ] Assert `ANGGOTA` memiliki `savings.view_own`, `savings.deposit_own`, `savings.withdraw_own`, dan **tidak** memiliki `savings.deposit`, `savings.withdraw`, `savings.approve`.
- [ ] Assert `SUPERADMIN` memiliki `savings.approve`, `savings.reject`, `savings.view_requests`, `audit.view`.

### 11.4 Test concurrency — `tests/concurrency/test_request_approval_concurrency.py`

Dua skenario: (1) dua petugas menyetujui **pengajuan yang sama**, dan (2) dua pengajuan tarik berbeda dari **anggota yang sama** diproses bersamaan.

#### Kenapa test ini memakai `SessionLocal()`, padahal test lain memakai `db_session`

Fixture `db_session` (Fase 2.1 bagian 7.1) membungkus seluruh test dalam satu transaksi luar yang **tidak pernah benar-benar di-commit** lalu di-rollback di akhir. Itu bagus untuk test biasa (isolasi otomatis), tetapi tidak cocok untuk concurrency: thread kedua adalah **koneksi database lain**, dan koneksi lain tidak bisa melihat data yang belum ter-commit. Kalau user, anggota, dan pengajuan dibuat lewat `db_session`, setiap thread akan gagal dengan `SavingsRequestNotFoundError` sebelum sempat menguji apa pun.

Karena itu test concurrency punya aturan sendiri:

1. Data setup dibuat lewat **session nyata** dan di-`commit()` sebelum thread dijalankan.
2. Setiap thread memakai `SessionLocal()` sendiri (satu koneksi per thread).
3. Karena datanya benar-benar tersimpan, test **wajib membersihkan datanya sendiri**. Kalau tidak, `tests/migration/test_migrations.py` (yang mengharapkan tabel `users` dan `members` kosong) akan gagal, dan nomor anggota/username bisa bentrok pada run berikutnya. Itu fungsi fixture `committed_db` di bawah.

```python
# File: tests/concurrency/test_request_approval_concurrency.py (file baru)
import threading
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import text

from app.core.database import SessionLocal
from app.models.enums import SavingsType, TransactionType
from app.models.savings import SavingsRecord
from app.repositories import savings_repository
from app.services import savings_request_service, savings_service
from tests.factories.user_factory import create_member_user, create_officer

_USERS = "(SELECT id FROM users WHERE username LIKE :p)"
# Urutan penghapusan mengikuti arah foreign key (anak dulu, induk belakangan)
_CLEANUP = [
    f"DELETE FROM audit_logs WHERE user_id IN {_USERS}",
    f"DELETE FROM savings_requests WHERE requested_by_user_id IN {_USERS}",
    f"DELETE FROM savings_records WHERE member_id IN (SELECT id FROM members WHERE user_id IN {_USERS})",
    f"DELETE FROM user_roles WHERE user_id IN {_USERS}",
    f"DELETE FROM members WHERE user_id IN {_USERS}",
    "DELETE FROM users WHERE username LIKE :p",
    "DELETE FROM role_permissions WHERE role_id IN (SELECT id FROM roles WHERE code LIKE :r)",
    "DELETE FROM roles WHERE code LIKE :r",
]


@pytest.fixture()
def committed_db():
    """Session NYATA: data yang di-commit terlihat oleh thread lain.
    Semua data diawali prefix unik, lalu dihapus saat test selesai."""
    db = SessionLocal()
    prefix = f"cc{uuid4().hex[:8]}"
    try:
        yield db, prefix
    finally:
        db.rollback()
        params = {"p": f"{prefix}%", "r": f"OFFICER_{prefix.upper()}%"}
        for stmt in _CLEANUP:
            db.execute(text(stmt), params)
        db.commit()
        db.close()


def _approve_in_parallel(pairs):
    """pairs = [(request_id, officer_id), ...]. Tiap thread memakai session sendiri."""
    barrier = threading.Barrier(len(pairs))

    def attempt(request_id, officer_id):
        db = SessionLocal()
        try:
            barrier.wait(timeout=10)
            savings_request_service.approve_request(db, request_id, actor_user_id=officer_id)
            return "ok"
        except Exception as exc:
            return type(exc).__name__
        finally:
            db.close()

    with ThreadPoolExecutor(max_workers=len(pairs)) as pool:
        futures = [pool.submit(attempt, r, o) for r, o in pairs]
        return [f.result(timeout=30) for f in futures]


@pytest.mark.integration
@pytest.mark.concurrency
def test_two_officers_approving_same_request_creates_single_record(committed_db):
    db, p = committed_db
    user, member = create_member_user(db, f"{p}-m", f"UB-{p}")
    officer_1 = create_officer(db, f"{p}-o1", "savings.approve")
    officer_2 = create_officer(db, f"{p}-o2", "savings.approve")
    db.commit()   # WAJIB: supaya terlihat oleh thread
    request = savings_request_service.create_own_request(
        db, user.id, TransactionType.DEPOSIT, SavingsType.SUKARELA, Decimal("100000"))

    results = _approve_in_parallel([(request.id, officer_1.id), (request.id, officer_2.id)])

    assert results.count("ok") == 1
    assert "SavingsRequestAlreadyProcessedError" in results

    fresh = SessionLocal()
    try:
        assert fresh.query(SavingsRecord).filter_by(member_id=member.id).count() == 1
    finally:
        fresh.close()


@pytest.mark.integration
@pytest.mark.concurrency
def test_approving_two_withdrawals_cannot_overdraw_balance(committed_db):
    db, p = committed_db
    user, member = create_member_user(db, f"{p}-m", f"UB-{p}")
    officer_1 = create_officer(db, f"{p}-o1", "savings.approve")
    officer_2 = create_officer(db, f"{p}-o2", "savings.approve")
    db.commit()
    savings_service.deposit(db, member.id, SavingsType.SUKARELA, Decimal("100000"),
                            actor_user_id=officer_1.id)
    # Dua pengajuan tarik 80.000 dari saldo 100.000: keduanya lolos cek awal (fail-fast)
    req_a = savings_request_service.create_own_request(
        db, user.id, TransactionType.WITHDRAWAL, SavingsType.SUKARELA, Decimal("80000"))
    req_b = savings_request_service.create_own_request(
        db, user.id, TransactionType.WITHDRAWAL, SavingsType.SUKARELA, Decimal("80000"))

    results = _approve_in_parallel([(req_a.id, officer_1.id), (req_b.id, officer_2.id)])

    assert results.count("ok") == 1
    assert "InsufficientBalanceError" in results

    fresh = SessionLocal()
    try:
        balance = savings_repository.get_balance(fresh, member.id, SavingsType.SUKARELA)
        assert balance == Decimal("20000")   # tidak pernah negatif
    finally:
        fresh.close()
```

**Yang diuji masing-masing:**
- **Test 1:** lock pada baris `savings_requests`. Hanya satu petugas yang berhasil, dan hanya satu baris `savings_records` yang terbentuk.
- **Test 2:** lock pada baris `Member`. Dua pengajuan berbeda dari anggota yang sama tidak saling mengunci lewat `savings_requests`, jadi yang mencegah saldo minus adalah `get_by_id_for_update` di `apply_withdrawal`. Kalau lock itu hilang, test ini jadi merah.

> **Catatan untuk test concurrency lain** (misalnya `tests/concurrency/test_withdrawal_concurrency.py` dari Fase 3.1): kalau memakai pola `db_session.commit()` lalu thread dengan `SessionLocal()`, datanya tidak terlihat oleh thread. Pindahkan ke pola `committed_db` di atas agar tidak rapuh.

**Cara menjalankan saja file ini:**

```powershell
docker compose -f docker-compose.test.yml up -d test-db
docker compose -f docker-compose.test.yml run --rm --entrypoint pytest test-runner -q tests/concurrency/test_request_approval_concurrency.py
```

Kalau salah satu test gagal dengan **dua** hasil error (bukan satu `ok` dan satu error bisnis), periksa urutan di `approve_request`. Lock harus dipegang dari `get_by_id_for_update` sampai `commit()` tanpa commit di tengah.

### 11.5 Menjalankan

Tidak ada perintah baru. Pakai perintah utama Fase 2.1 bagian 17.1:

```powershell
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from test-runner
```

Untuk debugging cepat saja file baru:

```powershell
docker compose -f docker-compose.test.yml up -d test-db
docker compose -f docker-compose.test.yml run --rm --entrypoint pytest test-runner -q tests/api/test_savings_requests_api.py tests/concurrency/test_request_approval_concurrency.py
```

---

## 12. Dampak ke Dokumen dan Kode Lain (agar semuanya selaras)

| Dokumen / file | Yang perlu disesuaikan |
| --- | --- |
| **Fase 4**, bagian 6 langkah 4 (SQL manual `ANGGOTA` → `savings.view_own`) | **Hapus langkah itu.** Sudah dijamin oleh migration Fase 5.1 Langkah 1. Perbarui juga catatan "tiap kali bikin database test baru SQL ini perlu dijalankan ulang", karena sekarang tidak perlu lagi. |
| **Fase 4**, bagian 6 langkah 2 | Urutan tetap: `alembic upgrade head` sudah otomatis membawa seed baru. |
| **Fase 3**, bagian 3 ("Tidak termasuk": dual-approval) dan **Fase 3.2** bagian 6 | Beri catatan: *maker-checker untuk transaksi yang diinisiasi anggota sudah dikerjakan di Fase 5.1; dual-approval berjenjang tetap ditunda.* |
| **Fase 3.3** "Saran lanjutan" no. 2 (`soft_delete_member` tanpa `actor_user_id`) | Selesai di Fase 5.1 Langkah 7.2. |
| **Fase 2.1** `tests/integration/test_soft_delete.py` | Panggilan `soft_delete_member` ditambah `actor_user_id`. |
| **Fase 2.1** `tests/migration/test_migrations.py` | Tambah assertion tabel dan permission baru (bagian 11.3). |
| Frontend (`frontend/`) | Lihat bagian 13. **Tidak diubah di fase ini.** |

Kode `app/` yang **tidak** berubah: model `Member`, `SavingsRecord`, `AuditLog`, rumus saldo, `require_permission`, `get_current_user_id`, handler exception terpusat.

---

## 13. Catatan untuk Frontend (dikerjakan di dokumen terpisah)

Fase ini hanya backend, sesuai pola "satu fase, satu tanggung jawab". Agar tidak ada kejutan, ini yang nanti perlu dibuat di `frontend/` (sebagai Fase 5.2, bukan di sini):

- Halaman `/anggota`: form "Ajukan setoran/penarikan" memanggil `POST /savings/deposit/me` / `/withdraw/me`, plus daftar status pengajuan dari `GET /savings/requests/me`.
- Halaman `/petugas`: tabel antrean dari `GET /savings/requests/pending` dengan tombol Setujui/Tolak (pola HTMX yang sama seperti persetujuan anggota di Fase 4). Pesan error dari handler (`detail`) sudah cukup ramah untuk ditampilkan apa adanya lewat fungsi `pesan()` yang sudah ada.
- Halaman audit sederhana untuk petugas dari `GET /audit-logs`.
- Deteksi peran di `login()` frontend saat ini memakai pemanggilan `/members/pending`. Itu tetap berfungsi, tidak perlu diubah.

---

## 14. Checklist Checkpoint Fase 5.1

Kerjakan berurutan, jalankan test setelah tiap langkah, **commit kecil per langkah**.

* [ ] **CP-5.1.1:** Migration seed `savings.view_own` → `ANGGOTA` (fail-loud, idempoten). Hapus SQL manual dari Fase 4.
* [ ] **CP-5.1.2:** `RequestStatus`, 3 exception baru, model `SavingsRequest`, migration tabel (import model di `alembic/env.py`).
* [ ] **CP-5.1.3:** Migration 6 permission baru (setval sequence, tanpa id hardcode) dan pembagian ke `ANGGOTA`/`SUPERADMIN`.
* [ ] **CP-5.1.4:** Refactor `savings_service`: `apply_deposit`/`apply_withdrawal`. **Suite lama harus tetap 41 lulus sebelum lanjut.**
* [ ] **CP-5.1.5:** `savings_request_repository`, schema (`SavingsOwnRequest` sebagai dasar), `savings_request_service`.
* [ ] **CP-5.1.6:** 6 endpoint baru di `routers/savings.py` (route statis dulu).
* [ ] **CP-5.1.7:** Audit anggota lengkap: `soft_delete_member` (`actor_user_id` wajib + audit), `register_member` + `REGISTER`; sesuaikan test soft delete lama.
* [ ] **CP-5.1.8:** `GET /audit-logs` (repository, schema, service, router, `main.py`).
* [ ] **CP-5.1.9:** Seluruh test baru bagian 11 (unit/API/integration/migration/concurrency) hijau; seluruh test lama tetap hijau.
* [ ] **CP-5.1.10:** Uji manual end-to-end di `/docs` (lihat bagian 15), perbarui dokumen terkait (bagian 12), commit.

## 15. Uji Manual End-to-End (Definisi Selesai)

1. Daftarkan anggota baru → login SUPERADMIN → setujui. Cek `GET /audit-logs?entity=member&entity_id=<id>`: harus ada `REGISTER` (pelaku = anggota itu) dan `APPROVE` (pelaku = SUPERADMIN).
2. Login anggota → `POST /savings/deposit/me` (SUKARELA, 100000) → `202 PENDING`. `GET /savings/balance/me` masih `0`.
3. SUPERADMIN: `GET /savings/requests/pending` → approve. Saldo anggota menjadi `100000`. Audit `savings_request` dan `savings_record` memperlihatkan siapa mengajukan dan siapa menyetujui.
4. Anggota `POST /savings/withdraw/me` (SUKARELA, 30000) → approve → saldo `70000`.
5. Anggota `POST /savings/withdraw/me` (WAJIB) → `400` saat diajukan.
6. Anggota `POST /savings/withdraw/me` (SUKARELA, 999999999) → `400` (saldo tidak cukup).
7. Anggota coba `POST /savings/deposit` dengan `member_id` → `403`.
8. SUPERADMIN `DELETE /members/{id}` → `204`. `GET /audit-logs?action=SOFT_DELETE` memperlihatkan pelaku.
9. Seluruh suite di Docker hijau, termasuk test lama.

## 16. Catatan Arsitektur dan Keputusan yang Sengaja Ditunda

- **Kenapa pengecekan saldo dilakukan dua kali (saat mengajukan dan saat menyetujui)?** Yang pertama hanya *fail-fast* demi pengalaman pengguna (tanpa lock, bisa basi). Yang kedua adalah yang sah (dengan row lock `Member`), dan satu-satunya yang menjamin saldo tidak minus. Jangan menghapus yang kedua karena "sudah dicek di awal".
- **Pengajuan tarik yang menumpuk** (anggota mengajukan 5× tarik 80.000 dari saldo 100.000): semuanya sah diajukan, tetapi hanya yang pertama bisa disetujui. Sisanya gagal saat persetujuan dan bisa ditolak petugas. Reservasi saldo sengaja tidak dibangun (YAGNI). Kalau di lapangan ini jadi gangguan, buka fase baru.
- **Urutan lock** selalu `savings_requests` → `members`. Fungsi baru apa pun yang mengunci keduanya harus mengikuti urutan ini agar tidak terjadi deadlock.
- **Hardening audit di level database** (trigger yang menolak `UPDATE`/`DELETE` pada `audit_logs`, atau role database khusus aplikasi tanpa hak tersebut) dicatat sebagai opsi saat sistem benar-benar dipakai produksi.
- Setiap item dari tabel "Tidak termasuk" di bagian 2 yang kelak dikerjakan harus menjadi **fase baru dengan dokumen sendiri**, bukan disisipkan diam-diam ke fase ini.

**Prinsip yang sama seperti fase sebelumnya:** test yang baik bukan yang selalu hijau, tapi yang jadi merah begitu aturan bisnis atau keamanan benar-benar dilanggar.
