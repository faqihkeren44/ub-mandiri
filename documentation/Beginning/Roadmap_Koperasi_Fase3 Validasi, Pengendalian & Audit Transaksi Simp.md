# Roadmap Koperasi — Fase 3 (Revisi): Validasi, Pengendalian & Audit Transaksi Simpanan

## Catatan Revisi

Versi sebelumnya dari dokumen ini mengasumsikan keberadaan **Fase 2 Bagian B** (tabel `savings_types`, `savings_accounts`, `ledger_entries`). Dokumen itu tidak pernah dibuat dan bukan bagian dari proyek ini. Revisi ini membangun Fase 3 **langsung di atas fondasi yang benar-benar ada**:

- Fase 1 — Prototype (`Member`, `SavingsRecord`, autentikasi dasar)
- Fase 1.5 — Alur approval admin, `SavingsType`/`TransactionType` sebagai `Enum`
- Fase 2 Bagian A — RBAC (`users`/`roles`/`permissions`), `MemberStatus` enum, row locking untuk `member_number_counters`, `audit_logs`, soft delete
- Fase 2.1 — Automated testing & Docker

Konsekuensi konkret dari revisi ini:

1. **Tidak ada tabel baru** `savings_accounts` atau `savings_types`. Transaksi tetap dicatat di `savings_records` — tabel ini sejak Fase 1 memang sudah berbentuk ledger (satu baris = satu transaksi, saldo dihitung `SUM()`), jadi tidak perlu dibangun ulang.

- Aturan "simpanan wajib tidak bisa ditarik" tetap berupa pengecekan terhadap `Enum` seperti di Fase 1.5, bukan dibaca dari tabel master. Memindahkannya ke tabel master adalah pekerjaan terpisah yang sengaja **ditunda**, dicatat di bagian 12.

2. Permission `savings.manage_types` dihapus — tidak relevan tanpa tabel master.
3. Row locking butuh pendekatan berbeda karena tidak ada baris "akun" per (anggota, jenis simpanan) untuk dikunci. Solusi: kunci baris `Member` (lihat Langkah 7).
4. `app/core/exceptions.py` — di Fase 2A cuma muncul di diagram folder tanpa pernah ada isinya. Di sini **benar-benar dibangun** (Langkah 10), dengan kode konkret.
5. Kode status HTTP tetap **400** untuk seluruh error bisnis dari service, konsisten dengan Fase 1–2A yang sudah berjalan dan sudah di-test — bukan `404`/`409` seperti draf sebelumnya.

## 1. Tujuan

1. Hanya anggota berstatus `ACTIVE` dan belum soft-delete yang boleh bertransaksi simpanan.
2. Anggota hanya boleh bertransaksi pada data miliknya sendiri (diidentifikasi dari `Member.user_id` ← token), kecuali dicatatkan oleh petugas berwenang lewat permission RBAC.
3. Aturan "simpanan wajib tidak bisa ditarik" tetap ditegakkan konsisten di `savings_service`, memakai `Enum` yang sudah ada — bukan tabel master baru.
4. Saldo tidak boleh jadi negatif akibat transaksi konkuren — dijamin lewat row locking.
5. `audit_logs` (sudah ada dari Fase 2A) diperluas mencakup transaksi setor/tarik.
6. Perubahan `savings_records` dan `audit_logs` tersimpan sebagai satu transaksi atomik.
7. Exception handling terpusat benar-benar dibangun, disertai testing otomatis untuk skenario berhasil, ditolak, dan konkuren.

## 2. Prasyarat

- [ ] Fase 1 dan Fase 1.5 sudah berjalan dan teruji (approval flow, `SavingsType`/`TransactionType` sebagai `Enum`).
- [ ] RBAC Fase 2A aktif: `users`, `roles`, `permissions`, `user_roles`, `role_permissions`, `require_permission(code)`.
- [ ] `Member.status` sudah `MemberStatus` enum, soft delete (`deleted_at`) sudah diterapkan di seluruh query baca.
- [ ] `audit_logs` sudah dipakai oleh approve/reject anggota.
- [ ] Integration test memakai PostgreSQL lokal via Docker sesuai Fase 2.1, bukan Supabase berisi data sungguhan.
- [ ] Git bersih, pekerjaan Fase 2A sudah di-commit sebagai titik aman.

Tidak ada prasyarat terkait Fase 2B — dihapus dari revisi ini.

## 3. Cakupan

### Termasuk

- Validasi status anggota (`ACTIVE`, belum soft-delete) di service transaksi.
- Validasi kepemilikan data simpanan berdasarkan token, bukan `member_id` yang dikirim bebas oleh pemanggil.
- Otorisasi granular lewat permission RBAC (`savings.view_own`, `savings.view_all`, `savings.deposit`, `savings.withdraw`).
- Validasi nominal: harus `Decimal` positif, sesuai presisi kolom `Numeric(12,2)`.
- Pengamanan saldo dari transaksi konkuren lewat row locking pada `Member`.
- Audit log untuk setor dan tarik, memakai tabel `audit_logs` yang sudah ada.
- Transaksi database atomik untuk `savings_records` + `audit_logs`.
- Exception handling terpusat (`app/core/exceptions.py` + handler FastAPI).
- Unit, integration, dan concurrency test.

### Tidak termasuk — ditunda

- Tabel master `savings_types` (migrasi aturan dari `Enum` ke data).
- Tabel `savings_accounts` terpisah dan locking per akun yang presisi.
- Ledger akuntansi dua sisi, modul kas/bank, pinjaman, SHU otomatis.
- Dual-approval transaksi, workflow koreksi/reversal formal.
- Integrasi payment gateway/notifikasi eksternal.
- Refresh token rotation, 2FA.

Fitur yang ditunda tidak boleh disisipkan setengah jadi ke fase ini.

## 4. Yang Perlu Dipelajari — Teknologi

### 4.1 Validasi berlapis

- **Schema/Pydantic:** bentuk request, tipe data, nominal harus positif.
- **Service:** aturan bisnis — status anggota, kepemilikan, jenis simpanan, saldo.
- **Database:** foreign key, not-null, enum constraint.
- **RBAC dependency:** memastikan aktor berizin menjalankan aksi.

Validasi frontend bukan pengaman; semua aturan penting ditegakkan di backend.

### 4.2 Transaksi database atomik

Satu operasi setor/tarik menyimpan `savings_records` + `audit_logs` dalam satu transaksi: ambil & validasi → (kunci baris bila perlu) → hitung & validasi saldo → `INSERT savings_records` → `INSERT audit_logs` → `commit()` sekali → `rollback()` bila gagal. Pola ini meneruskan keputusan Fase 2A: `audit_log_repository.create()` tidak `commit()` sendiri.

### 4.3 Row locking tanpa tabel akun

Karena tidak ada baris "akun" per (anggota, jenis simpanan), pilihan paling sederhana dan konsisten dengan KISS adalah **mengunci baris `Member`** milik anggota yang bertransaksi, bukan membuat tabel baru:

```python
# app/repositories/member_repository.py — tambahan
from sqlalchemy import select
from app.models.member import Member

def get_by_id_for_update(db: Session, member_id: int) -> Member | None:
    stmt = select(Member).where(Member.id == member_id).with_for_update()
    return db.execute(stmt).scalar_one_or_none()
```

Efeknya: dua transaksi simpanan (bahkan jenis simpanan berbeda) milik anggota yang sama akan diserialisasi — satu menunggu satu lainnya selesai. Granularitasnya lebih kasar dibanding mengunci per jenis simpanan, tapi:

- Tidak butuh tabel baru atau migration tambahan.
- Cukup mencegah race condition saldo kembar/minus — itulah tujuan utama di fase ini.
- Untuk skala satu koperasi kecil di tahap belajar ini, satu anggota jarang melakukan dua transaksi simpanan jenis berbeda pada waktu nyaris bersamaan.

**Alternatif yang TIDAK dipakai di fase ini (dicatat sebagai opsi lanjutan):** PostgreSQL advisory lock (`pg_advisory_xact_lock(hashtext(...))`) terkunci per kombinasi `(member_id, savings_type)` tanpa butuh baris fisik — lebih presisi tapi menambah konsep baru yang belum pernah dipakai di proyek ini. Ditunda sampai terbukti jadi bottleneck nyata (YAGNI). Kalau kelak kamu benar-benar membangun tabel `savings_accounts`, locking per baris akun adalah solusi yang lebih tepat dan advisory lock jadi tidak perlu lagi.

### 4.4 Append-only

`savings_records` sudah dirancang append-only sejak Fase 1 (tidak ada kolom `balance`, selalu `SUM()`). Prinsip ini bukan hal baru di Fase 3 — hanya ditegaskan ulang: jangan mengedit/menghapus baris transaksi yang sudah commit untuk "memperbaiki" saldo.

### 4.5 Audit log yang dapat dipercaya

Audit log minimal menjawab: siapa, aksi apa, data mana yang terdampak, kapan, berapa nominal. Ditulis pada transaksi database yang sama dengan `savings_records` — jangan mencatat audit "berhasil" sebelum insert transaksi benar-benar commit.

### 4.6 Pengujian concurrency

Dua transaksi berjalan bersamaan wajib diuji dengan PostgreSQL sungguhan (via Docker, sesuai Fase 2.1) — SQLite tidak merepresentasikan `SELECT ... FOR UPDATE` secara setara.

## 5. Yang Perlu Dipelajari — Domain Koperasi

- Status `ACTIVE` menandakan anggota sudah disetujui dan berhak memakai layanan simpanan.
- `PENDING`/`REJECTED`/soft-deleted tidak boleh bertransaksi.
- Penyetoran dan penarikan harus punya bukti pencatatan yang bisa ditelusuri (audit log).
- Saldo bukan angka yang boleh diedit langsung — harus konsisten dengan akumulasi `savings_records`.
- Petugas yang mencatat transaksi atas nama anggota harus bisa dibedakan dari anggota pemilik data (lewat `actor_user_id` di audit log).
- Hak melihat, menyetor, dan menarik adalah kewenangan berbeda — jangan disamakan dengan satu permission umum.

## 6. Desain Otorisasi

Permission granular (dihapus: `savings.manage_types`, tidak relevan tanpa tabel master):

| Permission code | Kegunaan |
| --- | --- |
| `savings.view_own` | Anggota melihat saldo dan riwayat simpanannya sendiri |
| `savings.view_all` | Petugas berwenang melihat saldo/riwayat anggota lain |
| `savings.deposit` | Mencatat transaksi setor |
| `savings.withdraw` | Mencatat transaksi tarik |

Prinsip yang tetap berlaku: permission menjawab boleh melakukan aksi apa, validasi kepemilikan menjawab boleh akses data siapa, validasi status anggota menjawab apakah pemilik data memenuhi syarat. Tiga hal berbeda, diperiksa di tempat berbeda.

Seed awal: SUPERADMIN mendapat keempat permission ini, memakai pola bulk\_insert yang sama seperti Fase 2A Langkah 2. Role lain menyusul sesuai kebutuhan organisasi, tidak diasumsikan otomatis.

## 7. Langkah Kerja - Detail Implementasi

### Langkah 1 - Audit kondisi Fase 1.5 dan 2A yang sebenarnya

Periksa savings\_service.py (Fase 1.5) dan member\_service.py/security.py (Fase 2A) benar-benar berjalan dan teruji. Pastikan require\_permission(code) sudah dipakai di endpoint lain sebagai referensi pola. Jangan cek keberadaan tabel savings\_types atau savings\_accounts - keduanya memang tidak ada dan tidak akan dibuat di fase ini.

### Langkah 2 - Tambah permission transaksi lewat migration

Gunakan pola bulk\_insert yang sama seperti Fase 2A Langkah 2, melanjutkan id permission yang sudah ada (members.\* memakai id 1 sampai 3). Cek dulu isi tabel permissions di database aktual sebelum menentukan id baru, supaya tidak bentrok.

```python
# alembic/versions/xxxx_add_savings_permissions.py
import sqlalchemy as sa
from alembic import op


def upgrade():
    permissions_table = sa.table(
        'permissions', sa.column('id', sa.Integer), sa.column('code', sa.String), sa.column('name', sa.String)
    )
    op.bulk_insert(permissions_table, [
        {'id': 4, 'code': 'savings.view_own', 'name': 'Melihat saldo dan riwayat sendiri'},
        {'id': 5, 'code': 'savings.view_all', 'name': 'Melihat saldo dan riwayat semua anggota'},
        {'id': 6, 'code': 'savings.deposit', 'name': 'Mencatat transaksi setor'},
        {'id': 7, 'code': 'savings.withdraw', 'name': 'Mencatat transaksi tarik'},
    ])
    role_permissions_table = sa.table(
        'role_permissions', sa.column('role_id', sa.Integer), sa.column('permission_id', sa.Integer)
    )
    op.bulk_insert(role_permissions_table, [
        {'role_id': 1, 'permission_id': 4},
        {'role_id': 1, 'permission_id': 5},
        {'role_id': 1, 'permission_id': 6},
        {'role_id': 1, 'permission_id': 7},
    ])


def downgrade():
    op.execute('DELETE FROM role_permissions WHERE permission_id IN (4,5,6,7)')
    op.execute('DELETE FROM permissions WHERE id IN (4,5,6,7)')
```

### Langkah 3 - Validasi status anggota terpusat

Tambahkan fungsi get\_active\_member di member\_repository.py yang mengecek tiga syarat sekaligus: status ACTIVE, deleted\_at kosong, dan anggota ditemukan. Dicek di service, bukan cuma di router, supaya tetap aman walau dipanggil dari jalur lain seperti script atau background task.

Aturan: anggota tidak ditemukan, berstatus PENDING, berstatus REJECTED, atau deleted\_at terisi, semuanya berarti transaksi ditolak. Hanya ACTIVE dan belum dihapus yang lanjut ke validasi berikutnya.

```python
# app/repositories/member_repository.py - tambahan
def get_active_member(db: Session, member_id: int) -> Member | None:
    return (
        db.query(Member)
        .filter(
            Member.id == member_id,
            Member.status == MemberStatus.ACTIVE,
            Member.deleted_at.is_(None),
        )
        .first()
    )
```

### Langkah 4 - Validasi kepemilikan

Untuk endpoint milik sendiri: identitas pemanggil berasal dari token lewat require\_permission, lalu dicari Member dengan user\_id yang cocok. Jangan menerima member\_id dari body request sebagai identitas pemanggil.

Untuk transaksi oleh petugas: petugas lolos require\_permission savings.deposit atau savings.withdraw, lalu boleh menentukan member\_id tujuan secara eksplisit di request. actor\_user\_id di audit log tetap selalu berasal dari token, bukan dari body, supaya jelas siapa pelaku aksi, bukan cuma siapa pemilik data.

Fungsi bantu untuk memetakan token ke pemilik data:

```python
# app/repositories/member_repository.py - tambahan untuk resolusi kepemilikan
def get_by_user_id(db: Session, user_id: int) -> Member | None:
    return (
        db.query(Member)
        .filter(Member.user_id == user_id, Member.deleted_at.is_(None))
        .first()
    )
```

Dipakai konkret di Langkah 9 untuk endpoint milik sendiri.

### Langkah 5 - Nominal memakai Decimal

Schema SavingsRequest dan BalanceResponse diubah dari float menjadi Decimal, dengan validasi amount harus lebih besar dari nol di level Pydantic.

Catatan migrasi kontrak: sejak Fase 1, amount di schema ditulis float meski kolom database sudah Numeric. Ini perbaikan yang tertunda sejak lama, bukan hal baru di Fase 3, sekarang baru benar-benar diselaraskan. Secara format JSON tidak ada perubahan di sisi klien: angka biasa di body request tetap diterima, Pydantic yang mengonversinya ke Decimal secara presisi di sisi Python.

```python
# app/schemas/savings.py - diubah
from decimal import Decimal
from pydantic import BaseModel, Field
from app.models.enums import SavingsType


class SavingsRequest(BaseModel):
    member_id: int
    savings_type: SavingsType
    amount: Decimal = Field(gt=0)


class BalanceResponse(BaseModel):
    member_id: int
    savings_type: SavingsType
    balance: Decimal
```

### Langkah 6 - Amankan transaksi setor

Alur service deposit: validasi anggota aktif, lalu insert savings\_records dan audit\_logs dalam satu transaksi atomik, commit sekali di akhir, rollback kalau ada error.

Baris pertama deposit dan withdraw mengonversi savings\_type lewat SavingsType(savings\_type) - ini jaga-jaga karena konversi string ke enum cuma otomatis terjadi di lapisan Pydantic saat lewat endpoint API. Kalau service dipanggil langsung (lewat test atau script), tidak ada yang mengonversi, dan savings\_type.value akan gagal kalau yang masuk masih string polos.

```python
# app/services/savings_service.py - deposit diubah
from decimal import Decimal
from app.core.exceptions import MemberNotActiveError
from app.models.savings import SavingsRecord
from app.models.enums import SavingsType, TransactionType
from app.repositories import member_repository, savings_repository, audit_log_repository


def deposit(db, member_id: int, savings_type: SavingsType, amount: Decimal, actor_user_id: int) -> SavingsRecord:
    savings_type = SavingsType(savings_type)
    member = member_repository.get_active_member(db, member_id)
    if member is None:
        raise MemberNotActiveError('Anggota tidak aktif atau tidak ditemukan')

    try:
        record = SavingsRecord(
            member_id=member.id, savings_type=savings_type,
            transaction_type=TransactionType.DEPOSIT, amount=amount,
        )
        db.add(record)
        db.flush()

        audit_log_repository.create(
            db, user_id=actor_user_id, action='DEPOSIT',
            entity='savings_record', entity_id=record.id,
            new_value={
                'member_id': member.id,
                'savings_type': savings_type.value,
                'amount': str(amount),
            },
        )
        db.commit()
        db.refresh(record)
        return record
    except Exception:
        db.rollback()
        raise
```

### Langkah 7 - Amankan transaksi tarik dengan row locking pada Member

Urutan wajib: validasi anggota aktif, kunci baris Member dengan SELECT FOR UPDATE, pastikan jenis simpanan mengizinkan penarikan, hitung saldo dari savings\_records setelah lock diperoleh, validasi nominal tidak melebihi saldo, insert savings\_records WITHDRAWAL, insert audit\_logs, commit sekali.

Ini pola row locking yang sama persis dengan yang dipakai Fase 2A untuk member\_number\_counters, diterapkan ke konteks yang berbeda: di sini yang dikunci adalah baris Member itu sendiri, bukan tabel counter terpisah.

```python
# app/repositories/member_repository.py - tambahan untuk locking
from sqlalchemy import select


def get_by_id_for_update(db: Session, member_id: int) -> Member | None:
    stmt = select(Member).where(Member.id == member_id).with_for_update()
    return db.execute(stmt).scalar_one_or_none()
```

```python
# app/services/savings_service.py - withdraw diubah
from app.core.exceptions import (
    MemberNotActiveError,
    WithdrawalNotAllowedError,
    InsufficientBalanceError,
)


def withdraw(db, member_id: int, savings_type: SavingsType, amount: Decimal, actor_user_id: int) -> SavingsRecord:
    savings_type = SavingsType(savings_type)
    try:
        member = member_repository.get_by_id_for_update(db, member_id)
        if member is None or member.status != MemberStatus.ACTIVE or member.deleted_at is not None:
            raise MemberNotActiveError('Anggota tidak aktif atau tidak ditemukan')

        if savings_type == SavingsType.WAJIB:
            raise WithdrawalNotAllowedError('Simpanan wajib tidak bisa ditarik')

        balance = savings_repository.get_balance(db, member.id, savings_type)
        if amount > balance:
            raise InsufficientBalanceError('Saldo tidak mencukupi')

        record = SavingsRecord(
            member_id=member.id, savings_type=savings_type,
            transaction_type=TransactionType.WITHDRAWAL, amount=amount,
        )
        db.add(record)
        db.flush()

        audit_log_repository.create(
            db, user_id=actor_user_id, action='WITHDRAWAL',
            entity='savings_record', entity_id=record.id,
            new_value={
                'member_id': member.id,
                'savings_type': savings_type.value,
                'amount': str(amount),
            },
        )
        db.commit()
        db.refresh(record)
        return record
    except Exception:
        db.rollback()
        raise
```

Penting: lock harus tetap dipegang dari saat get\_by\_id\_for\_update dipanggil sampai commit di akhir. Jangan ada commit di tengah antara perolehan lock dan insert savings\_records - kalau lock dilepas lebih awal, manfaatnya hilang persis seperti catatan yang sama di Fase 2A untuk generate\_member\_number.

### Langkah 8 - Perluas audit log transaksi

Pakai tabel audit\_logs yang sudah ada dari Fase 2A, jangan membuat tabel audit kedua. Untuk transaksi simpanan, entity diisi savings\_record dan entity\_id diisi id baris savings\_records yang baru dibuat. Jangan menyimpan password, token, atau data rahasia ke audit log. Kalau transaksi gagal dan rollback, audit log yang sudah ditulis di transaksi yang sama ikut rollback - ini otomatis terjadi karena keduanya ada di satu blok try kecuali Exception yang sama seperti pada Langkah 6 dan 7.

### Langkah 9 - Perketat query saldo dan riwayat

Saldo tetap dihitung dari savings\_records, bukan angka yang dikirim client. Anggota hanya bisa membaca datanya sendiri lewat permission savings.view\_own, dipetakan dari token ke Member.user\_id. Petugas butuh savings.view\_all untuk membaca data anggota lain. Riwayat diurutkan deterministik, misalnya created\_at lalu id, dan sebaiknya mendukung pagination kalau riwayatnya panjang.

```python
# app/repositories/savings_repository.py - tambahan riwayat
def list_history(db: Session, member_id: int, savings_type: SavingsType | None = None, limit: int = 20, offset: int = 0):
    query = db.query(SavingsRecord).filter(SavingsRecord.member_id == member_id)
    if savings_type is not None:
        query = query.filter(SavingsRecord.savings_type == savings_type)
    return (
        query.order_by(SavingsRecord.created_at.desc(), SavingsRecord.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
```

```python
# app/services/savings_service.py - tambahan saldo dan riwayat dengan kepemilikan
from dataclasses import dataclass


@dataclass
class OwnBalanceResult:
    member_id: int
    balance: Decimal


def get_own_balance(db, actor_user_id: int, savings_type: SavingsType) -> OwnBalanceResult:
    member = member_repository.get_by_user_id(db, actor_user_id)
    if member is None:
        raise MemberNotActiveError('Anggota tidak ditemukan untuk akun ini')
    balance = savings_repository.get_balance(db, member.id, savings_type)
    return OwnBalanceResult(member_id=member.id, balance=balance)


def get_member_balance(db, member_id: int, savings_type: SavingsType) -> Decimal:
    # dipakai petugas lewat permission savings.view_all
    return savings_repository.get_balance(db, member_id, savings_type)


def get_history(db, member_id: int, savings_type: SavingsType | None, limit: int, offset: int):
    return savings_repository.list_history(db, member_id, savings_type, limit, offset)
```

```python
# app/routers/savings.py - tambahan endpoint saldo dan riwayat
@router.get('/balance/me', response_model=BalanceResponse)
def my_balance(
    savings_type: SavingsType,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission('savings.view_own')),
):
    result = savings_service.get_own_balance(db, actor_id, savings_type)
    return BalanceResponse(member_id=result.member_id, savings_type=savings_type, balance=result.balance)


@router.get('/balance/{member_id}', response_model=BalanceResponse)
def member_balance(
    member_id: int,
    savings_type: SavingsType,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission('savings.view_all')),
):
    balance = savings_service.get_member_balance(db, member_id, savings_type)
    return BalanceResponse(member_id=member_id, savings_type=savings_type, balance=balance)
```

Endpoint /balance/me dan /balance/{member\_id} sengaja dipisah, bukan satu endpoint dengan member\_id opsional - supaya permission yang dicek benar-benar savings.view\_own untuk data sendiri dan savings.view\_all untuk data anggota lain, tidak bisa tertukar lewat satu parameter yang sama.

Catatan soal OwnBalanceResult di router: router membaca result.member\_id dan result.balance tanpa meng-import OwnBalanceResult sama sekali - Python tidak butuh import untuk mengakses atribut suatu objek. Ini pola yang sama dengan router membaca record.id dari SavingsRecord di Langkah 6 dan 7. OwnBalanceResult adalah value object polos, cuma wadah dua nilai tanpa logika apa pun di dalamnya - diisi oleh service lewat query dan validasi kepemilikan, router cuma membawa hasilnya ke response HTTP, bukan mengambil data sendiri atau membuat keputusan. Ini bukan pelanggaran layering, karena batasnya bukan boleh-tidaknya router tahu bentuk data, tapi siapa yang membuat keputusan dan mengambil data mentah. Kalau jumlah value object seperti ini bertambah banyak nanti, bisa dipindah ke modul terpisah (app/services/dto.py) - itu soal kerapian, bukan soal layering yang salah.

Perbedaan tiga endpoint saldo yang pernah ada di proyek ini:

| Endpoint | Sumber member\_id | Permission | Status |
| --- | --- | --- | --- |
| GET /savings/balance (Fase 1.5) | query parameter bebas, member\_id siapa saja | tidak ada otorisasi sama sekali | HARUS DIHAPUS |
| GET /savings/balance/me (Fase 3) | dari token lewat get\_own\_balance | savings.view\_own | pengganti untuk anggota sendiri |
| GET /savings/balance/{member\_id} (Fase 3) | path parameter eksplisit | savings.view\_all | untuk petugas melihat data anggota lain |

GET /savings/balance dari Fase 1.5 dibangun sebelum RBAC ada (Fase 2A belum lahir saat itu) - siapa pun yang tahu member\_id anggota lain bisa melihat saldonya lewat query parameter bebas, tanpa login sama sekali. /balance/me dan /balance/{member\_id} di Fase 3 ini dimaksudkan sebagai PENGGANTI endpoint lama tersebut, bukan tambahan yang berdampingan. Endpoint GET /savings/balance dari Fase 1.5 wajib dihapus dari app/routers/savings.py saat Langkah 9 ini dikerjakan - kalau dibiarkan tetap ada, kebocoran data tanpa otorisasi tetap terbuka persis di samping dua endpoint baru yang sudah aman, dan seluruh validasi kepemilikan yang dibangun di langkah ini jadi percuma karena masih ada jalan pintas yang melewatinya.

### Langkah 10 - Bangun app/core/exceptions.py (belum pernah ada isinya)

Di Fase 2A, file ini cuma muncul di diagram struktur folder bertanda baru, tapi tidak pernah ada langkah yang benar-benar mengisinya. Di Fase 3 ini file tersebut benar-benar dibangun, dan dipakai mulai dari service setor/tarik di atas.

Semua subclass memakai status\_code 400, konsisten dengan konvensi yang sudah berjalan sejak Fase 1 dan sudah di-test di Fase 2.1 (bukan 404 atau 409 seperti draf sebelumnya).

```python
# app/core/exceptions.py - BARU, belum pernah ada isinya sebelum Fase 3
class AppError(Exception):
    status_code = 400

    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class MemberNotActiveError(AppError):
    pass


class SavingsRecordNotFoundError(AppError):
    pass


class InsufficientBalanceError(AppError):
    pass


class WithdrawalNotAllowedError(AppError):
    pass


class InvalidAmountError(AppError):
    pass
```

```python
# app/main.py - tambahan, handler terpusat
from fastapi import Request
from fastapi.responses import JSONResponse
from app.core.exceptions import AppError


@app.exception_handler(AppError)
def handle_app_error(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={'detail': exc.message})
```

Dengan handler terpusat ini, router tidak perlu lagi membungkus setiap pemanggilan service dengan try/except HTTPException sendiri-sendiri seperti di Fase 1.5 dan 2A. Router cukup memanggil service, raise AppError ditangkap otomatis oleh FastAPI lewat handler di atas.

Kenapa ini layak benar-benar dibangun, bukan sekadar disebut di diagram seperti Fase 2A: kalau service cuma melempar ValueError polos, setiap router harus menebak status code yang tepat dari isi pesan errornya - router jadi ikut memahami detail aturan bisnis yang bukan urusannya. Dengan exception bertipe seperti ini, service cukup melempar jenis error yang tepat, router tidak perlu tahu alasannya sama sekali, dan status code ditentukan satu kali saja di satu tempat.

Pemetaan exception yang dipakai di Fase 3:

| Exception | Dilempar kapan | Dipakai di |
| --- | --- | --- |
| MemberNotActiveError | Anggota tidak ditemukan, PENDING, REJECTED, atau soft-deleted | deposit dan withdraw (Langkah 6 dan 7) |
| WithdrawalNotAllowedError | Penarikan simpanan WAJIB | withdraw (Langkah 7) |
| InsufficientBalanceError | Nominal tarik melebihi saldo | withdraw (Langkah 7) |
| SavingsRecordNotFoundError | Dicadangkan untuk query detail transaksi per id | belum dipakai di deposit/withdraw, baru relevan di Langkah 9 |
| InvalidAmountError | Dicadangkan untuk validasi nominal di luar yang sudah ditangani Pydantic Field(gt=0) | belum dipakai - validasi dasar sudah cukup di level schema |

Dua kelas yang dicadangkan (SavingsRecordNotFoundError, InvalidAmountError) sengaja tetap ditulis walau belum dipakai konkret di Langkah 6 dan 7 - supaya kerangka exception sudah siap begitu Langkah 9 atau validasi tambahan dibutuhkan nanti, tanpa harus mengubah struktur app/core/exceptions.py lagi.

```python
# app/routers/savings.py - router jadi lebih tipis
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_permission
from app.schemas.savings import SavingsRequest, BalanceResponse
from app.services import savings_service

router = APIRouter(prefix='/savings', tags=['savings'])


@router.post('/deposit')
def deposit(
    data: SavingsRequest,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission('savings.deposit')),
):
    record = savings_service.deposit(db, data.member_id, data.savings_type, data.amount, actor_user_id=actor_id)
    return {'id': record.id, 'status': 'recorded'}


@router.post('/withdraw')
def withdraw(
    data: SavingsRequest,
    db: Session = Depends(get_db),
    actor_id: int = Depends(require_permission('savings.withdraw')),
):
    record = savings_service.withdraw(db, data.member_id, data.savings_type, data.amount, actor_user_id=actor_id)
    return {'id': record.id, 'status': 'recorded'}
```

Tidak ada lagi blok try/except HTTPException di dalam fungsi router - itu pengurangan duplikasi yang dulu cuma disebut sebagai tujuan di draf sebelumnya, sekarang benar-benar dilaksanakan lewat handler terpusat di Langkah 10.

### Langkah 11 - Testing otomatis

Gunakan pytest dan PostgreSQL lokal via Docker sesuai Fase 2.1, bukan membangun infrastruktur test baru.

Unit test service: setor nominal positif berhasil; setor nominal nol atau negatif ditolak Pydantic sebelum masuk service; tarik dengan saldo cukup berhasil; tarik melebihi saldo ditolak InsufficientBalanceError; tarik simpanan WAJIB ditolak WithdrawalNotAllowedError; anggota PENDING, REJECTED, soft-deleted, dan tidak ditemukan semuanya ditolak MemberNotActiveError; audit log dibuat bersama savings\_records dalam transaksi yang sama; kegagalan saat membuat audit log menyebabkan savings\_records ikut rollback.

Integration test API dan RBAC: tanpa token ditolak 401; token tidak valid ditolak 401; user tanpa permission savings.deposit ditolak 403; user tanpa permission savings.withdraw ditolak 403; anggota hanya bisa melihat saldo dan riwayat miliknya sendiri; anggota tidak bisa mengirim member\_id lain untuk mengakses data anggota lain; petugas berizin savings.view\_all bisa melihat data anggota lain; semua endpoint tetap memvalidasi status anggota ACTIVE.

Concurrency test PostgreSQL: siapkan satu anggota dengan saldo Rp100.000 di satu jenis simpanan; jalankan dua penarikan Rp80.000 secara bersamaan dari dua session database berbeda, menargetkan anggota yang sama; hasil yang benar adalah hanya satu transaksi berhasil, satu lagi ditolak karena saldo tidak cukup setelah lock dilepas; saldo akhir tidak boleh negatif; jumlah baris savings\_records bertambah tepat satu, bukan dua; audit log hanya ada untuk transaksi yang berhasil. Test ini harus benar-benar memakai dua koneksi database berbeda, bukan dua pemanggilan service berurutan di satu session yang sama.

## 8. Struktur Folder Terkait

Tambahan dan perubahan dari Fase 1.5 dan Fase 2A, bukan tabel atau folder baru di luar itu.

| File | Status |
| --- | --- |
| app/core/exceptions.py | Baru - benar-benar dibangun di Langkah 10 |
| app/core/security.py | Tidak berubah - require\_permission dari Fase 2A dipakai apa adanya |
| app/main.py | Diubah - tambah exception handler terpusat |
| app/models/savings.py | Tidak berubah - SavingsRecord dari Fase 1.5 dipakai apa adanya |
| app/schemas/savings.py | Diubah - amount dari float ke Decimal |
| app/repositories/member\_repository.py | Diubah - tambah get\_active\_member dan get\_by\_id\_for\_update |
| app/repositories/savings\_repository.py | Tidak berubah - get\_balance dari Fase 1.5 dipakai apa adanya |
| app/repositories/audit\_log\_repository.py | Tidak berubah - dari Fase 2A dipakai apa adanya |
| app/services/savings\_service.py | Diubah - deposit dan withdraw ditambah validasi status, kepemilikan, locking, dan audit |
| app/routers/savings.py | Diubah - lebih tipis, tidak ada try/except manual |
| alembic/versions/ | Tambahan - migration seed permission savings.\* |
| tests/unit/test\_savings\_service.py | Baru |
| tests/integration/test\_savings\_permissions.py | Baru |
| tests/integration/test\_savings\_audit.py | Baru |
| tests/concurrency/test\_withdrawal\_concurrency.py | Baru |

Tidak ada file savings\_type.py, savings\_account.py, atau ledger.py - semua itu berasal dari asumsi Fase 2B yang tidak ada.

## 9. Tabel Inti

Fase ini tidak membuat tabel baru selain seed permission. Tabel yang dipakai semuanya sudah ada:

| Tabel | Peran di Fase 3 |
| --- | --- |
| users, roles, permissions, user\_roles, role\_permissions | Identitas dan otorisasi, dari Fase 2A |
| members | Status ACTIVE, soft delete, dan baris yang dikunci saat penarikan |
| savings\_records | Sumber kebenaran saldo, dari Fase 1.5, tidak diubah strukturnya |
| audit\_logs | Jejak setor dan tarik, dari Fase 2A, dipakai ulang |

## 10. Alur Transaksi yang Diharapkan

Setor: autentikasi JWT, cek permission savings.deposit, cek anggota ACTIVE dan belum soft-delete, validasi nominal, insert savings\_records DEPOSIT, insert audit\_logs, commit, response berhasil.

Tarik: autentikasi JWT, cek permission savings.withdraw, SELECT Member FOR UPDATE, cek anggota ACTIVE dan belum soft-delete, cek aturan WAJIB tidak bisa ditarik, hitung saldo dari savings\_records, validasi saldo mencukupi, insert savings\_records WITHDRAWAL, insert audit\_logs, commit, response berhasil.

Kalau salah satu langkah sebelum commit gagal, tidak boleh ada savings\_records atau audit\_logs keberhasilan yang tertinggal - dijamin oleh blok try kecuali Exception yang melakukan rollback.

## 11. Kriteria Selesai Fase 3

1. Transaksi hanya bisa dilakukan untuk anggota ACTIVE yang belum soft-delete.
2. Akses data dibatasi berdasarkan kepemilikan atau permission petugas.
3. Aturan penarikan tetap konsisten memakai Enum yang sudah ada, ditegakkan di service.
4. Nominal uang diproses memakai Decimal, bukan float, sejak level schema sampai database.
5. Penarikan memakai row locking pada baris Member yang benar.
6. Saldo tidak bisa negatif akibat transaksi bersamaan.
7. savings\_records tidak bisa diedit atau dihapus lewat endpoint operasional biasa.
8. Audit log dan savings\_records tersimpan atomik dalam satu transaksi.
9. app/core/exceptions.py benar-benar ada isinya dan dipakai konsisten, dengan status\_code 400 untuk semua error bisnis.
10. Seluruh unit, integration, dan concurrency test lulus di PostgreSQL Docker sesuai Fase 2.1.

## 12. Catatan Arsitektur dan Keputusan yang Sengaja Ditunda

Locking di level Member, bukan di level akun per jenis simpanan, adalah trade-off sadar: lebih kasar granularitasnya tapi tidak butuh tabel baru. Kalau kelak kebutuhan nyata muncul (skala anggota dan transaksi jauh lebih besar), pertimbangkan dua jalan: pindah ke tabel savings\_accounts dengan locking per baris akun, atau pakai PostgreSQL advisory lock per kombinasi member dan jenis simpanan tanpa tabel baru. Jangan membangun salah satunya sekarang - itu YAGNI.

Memindahkan aturan boleh-tidaknya penarikan dari Enum ke tabel master jenis simpanan tetap jadi pekerjaan terpisah di masa depan, bukan bagian dari Fase 3 ini.

Jangan menambahkan kolom saldo yang bisa diedit bebas sebagai jalan pintas. savings\_records tetap append-only.

Ledger dua sisi, kas/bank, pinjaman, SHU otomatis, dual approval, refresh token rotation, dan 2FA semuanya tetap ditunda ke fase lanjutan, sama seperti yang sudah dicatat sejak Fase 2A.

## 13. Urutan Pengerjaan yang Disarankan

1. Audit kondisi Fase 1.5 dan 2A, commit baseline.
2. Tambahkan permission transaksi lewat migration.
3. Bangun app/core/exceptions.py dan daftarkan handler di main.py.
4. Implementasikan get\_active\_member dan validasi kepemilikan.
5. Ubah schema savings ke Decimal.
6. Amankan setor dengan audit log atomik.
7. Amankan tarik dengan row locking pada Member dan audit log atomik.
8. Rapikan endpoint saldo dan riwayat berdasarkan kepemilikan atau permission.
9. Tambahkan unit dan integration test.
10. Tambahkan concurrency test PostgreSQL via Docker.
11. Audit hasil, dokumentasikan, commit.

Selesaikan satu langkah, jalankan test yang relevan, periksa perubahan Git, baru lanjut ke langkah berikutnya.
