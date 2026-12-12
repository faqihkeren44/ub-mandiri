# Catatan Perbaikan Testing Koperasi (Setelah Fase 3.2)

## Ringkasan

| Tahap | Hasil test |
| --- | --- |
| Awal | 7 gagal, 34 lulus, 3 warning |
| Setelah perbaikan pertama | 3 gagal, 38 lulus, 3 warning |
| Setelah perbaikan kedua | **41 lulus**, 3 warning |

Dokumen ini terdiri dari dua bagian:

- 🔴 **Bagian 1: Error**, membuat test gagal dan wajib diperbaiki.
- 🟡 **Bagian 2: Warning**, test tetap lulus, tetapi ada utang teknis.

Masalah `passlib` dan `bcrypt` sengaja tidak dibahas di sini.

---

# 🔴 Bagian 1: Error

| No | Masalah | Test gagal | Yang diperbaiki |
| --- | --- | --- | --- |
| 1 | Login mengembalikan 400, bukan 401 | 2 | Kode aplikasi |
| 2 | `/members/pending` mengembalikan 403 | 2 | Kode aplikasi |
| 3 | Test masih menunggu `ValueError` | 2 | Kode test |
| 4 | `list_members()` kekurangan argumen | 1 | Kode aplikasi dan test |

## 1.1 Login mengembalikan 400, bukan 401

**Test yang gagal** (`tests/api/test_auth_api.py`):

- `test_login_wrong_password_returns_generic_error`
- `test_login_unknown_username_returns_same_generic_error`

**Pesan error:**

```text
assert 400 == 401
```

**Penyebab.** Pada Fase 3.2, `ValueError` diganti menjadi subclass `AppError`, dan `try/except` di router dihapus. Sebelumnya router yang mengubah error login menjadi `401`. Setelah dihapus, handler terpusat memakai `status_code` milik exception. `InvalidCredentialsError` tidak menentukan sendiri, sehingga mewarisi `400` dari `AppError`.

```text
InvalidCredentialsError -> mewarisi AppError.status_code = 400 -> response 400
```

Contoh kode di dokumen Fase 3.2 memang melewatkan hal ini.

**Tindakan.** Tetapkan `401` pada class exception di `app/core/exceptions.py`.

Kode lama:

```python
class InvalidCredentialsError(AppError):
    pass
```

Kode baru:

```python
class InvalidCredentialsError(AppError):
    status_code = 401
```

**Kenapa test tidak diubah.** `401` berarti autentikasi gagal, dan itu memang yang terjadi. Test-nya benar, aplikasinya yang salah.

## 1.2 `/members/pending` mengembalikan 403

**Test yang gagal:**

- `tests/api/test_member_api.py::test_list_pending_endpoint_returns_pending_members`
- `tests/integration/test_rbac_permissions.py::test_user_with_permission_can_view_pending`

**Pesan error:**

```text
assert 403 == 200
```

**Penyebab (dugaan kuat).** Kedua user test sudah punya `members.view_pending`, tetapi tetap ditolak. Penjelasan yang paling cocok adalah urutan route: `/{member_id}` didaftarkan sebelum `/pending`. FastAPI mencocokkan route dari atas ke bawah, sehingga `pending` ditangkap sebagai `member_id`. Route itu meminta permission `members.view_all`, maka hasilnya `403`.

> Catatan: isi `app/routers/members.py` tidak pernah diperiksa langsung. Kedua test lulus pada run berikutnya, tetapi cocokkan penjelasan ini dengan perubahan yang benar-benar kamu lakukan (`git diff app/routers/members.py`).

**Tindakan.** Daftarkan route statis sebelum route dinamis.

Urutan lama (perkiraan):

```python
@router.get("/{member_id}")  # menangkap "/pending" juga
...
@router.get("/pending")      # tidak pernah tercapai
```

Urutan baru:

```python
@router.get("")
@router.post("/register")
@router.get("/pending")      # statis
@router.get("/me")           # statis
@router.get("/{member_id}")  # dinamis, setelah route statis
```

Yang dipindahkan adalah decorator **beserta fungsinya**.

## 1.3 Test masih menunggu `ValueError`

**Test yang gagal** (`tests/integration/test_member_approval.py`):

- `test_approve_already_processed_member_is_rejected`
- `test_approve_unknown_member_raises_error`

**Pesan error:**

```text
app.core.exceptions.MemberNotFoundError: Anggota tidak ditemukan
app.core.exceptions.MemberAlreadyProcessedError: Anggota ini sudah diproses sebelumnya
```

**Penyebab.** Service sudah benar melempar exception baru. Keduanya turunan `AppError`, bukan `ValueError`, sehingga `pytest.raises(ValueError)` tidak menangkapnya. Test-nya yang ketinggalan.

**Tindakan.** Perbarui exception yang diharapkan.

Kode lama:

```python
with pytest.raises(ValueError, match="sudah diproses"):
    approve_member(db_session, member.id, actor_user_id=actor.id)

with pytest.raises(ValueError, match="tidak ditemukan"):
    approve_member(db_session, 99999999, actor_user_id=actor.id)
```

Kode baru:

```python
from app.core.exceptions import MemberAlreadyProcessedError, MemberNotFoundError

with pytest.raises(MemberAlreadyProcessedError, match="sudah diproses"):
    approve_member(db_session, member.id, actor_user_id=actor.id)

with pytest.raises(MemberNotFoundError, match="tidak ditemukan"):
    approve_member(db_session, 99999999, actor_user_id=actor.id)
```

Memakai class spesifik (bukan `AppError` saja) membuat test memastikan jenis kesalahannya tepat.

## 1.4 `list_members()` kekurangan argumen

**Test yang gagal:** `tests/integration/test_soft_delete.py::test_deleted_member_is_excluded_from_list`

**Pesan error:**

```text
TypeError: list_members() missing 3 required positional arguments: 'skip', 'limit', and 'search'
```

**Penyebab.** Fase 3.2 menambahkan paginasi dan pencarian. Fungsi di service mewajibkan tiga parameter baru, sementara test masih memanggil `list_members(db_session)`. Nilai default di repository dan router **tidak menurun** ke service. Lewat API tidak bermasalah karena router selalu mengirim ketiganya.

Fungsi itu juga kini mengembalikan tuple `(items, total)`, bukan list.

**Tindakan 1.** Beri nilai default di `app/services/member_service.py`.

Kode lama:

```python
def list_members(db: Session, skip: int, limit: int, search: str | None) -> tuple[list[Member], int]:
    return member_repository.list_members(db, skip, limit, search)
```

Kode baru:

```python
def list_members(
    db: Session, skip: int = 0, limit: int = 20, search: str | None = None
) -> tuple[list[Member], int]:
    return member_repository.list_members(db, skip, limit, search)
```

**Tindakan 2.** Bongkar tuple di `tests/integration/test_soft_delete.py`.

Kode lama:

```python
results = list_members(db_session)
```

Kode baru:

```python
results, _ = list_members(db_session)
```

Repository dan router tidak perlu diubah.

## 1.5 Log `ERROR` dari database yang bukan bug

```text
ERROR: invalid input value for enum member_status_enum: "NOT_A_REAL_STATUS"
```

Ini **diharapkan**. `test_database_rejects_invalid_member_status` sengaja memasukkan status tidak valid untuk membuktikan PostgreSQL menolaknya. Test-nya lulus, jadi tidak ada yang perlu diperbaiki.

---

# 🟡 Bagian 2: Warning

**Pesan warning:**

```text
PydanticDeprecatedSince20: Support for class-based `config` is deprecated,
use ConfigDict instead.
```

**Penyebab.** `class Config` adalah gaya Pydantic v1. Pydantic v2 masih mendukungnya, tetapi sudah menandainya usang dan akan menghapusnya di v3.

> Log terakhir yang tersedia (41 lulus) masih menampilkan warning ini. Jalankan ulang test setelah perubahan untuk memastikan hilang.

## 2.1 `app/core/config.py`

`Settings` adalah konfigurasi aplikasi, jadi memakai `SettingsConfigDict`.

Kode lama (mengikuti roadmap Fase 1):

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

Kode baru:

```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str
    secret_key: str
    access_token_expire_minutes: int = 30

settings = Settings()
```

Kalau `Settings` milikmu punya field atau opsi lain, pertahankan.

## 2.2 `app/schemas/savings.py`

`SavingsHistoryItem` adalah schema response, jadi memakai `ConfigDict`. Opsi `from_attributes=True` membuat Pydantic bisa membaca data dari object SQLAlchemy.

Kode lama:

```python
class SavingsHistoryItem(BaseModel):
    id: int
    savings_type: SavingsType
    transaction_type: TransactionType
    amount: Decimal
    created_at: datetime

    class Config:
        from_attributes = True
```

Kode baru:

```python
from pydantic import BaseModel, ConfigDict

class SavingsHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    savings_type: SavingsType
    transaction_type: TransactionType
    amount: Decimal
    created_at: datetime
```

Pastikan juga tidak ada `class Config` lain yang tersisa:

```powershell
Get-ChildItem -Recurse -Path app -Filter *.py | Select-String "class Config"
```

---

# Verifikasi

```powershell
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit --exit-code-from test-runner
```

`--build` diperlukan karena kode disalin ke dalam image. Target: **41 lulus**. Satu warning di luar cakupan dokumen ini masih akan muncul jika belum ditangani.

# Saran Lanjutan (Belum Tercatat Dikerjakan)

1. Batasi paginasi di router: `skip: int = Query(0, ge=0)` dan `limit: int = Query(20, ge=1, le=100)`.
2. Periksa `soft_delete_member`. Test memanggilnya tanpa `actor_user_id`, jadi pastikan audit log tidak terlewat.

# Pelajaran

- Saat test gagal, tentukan dulu apakah aplikasinya salah atau test-nya usang.
- Saat mengubah exception, signature, atau route, cari semua pemakainya, termasuk di `tests/`.
- Jalankan seluruh suite setelah perbaikan untuk menangkap regresi.
