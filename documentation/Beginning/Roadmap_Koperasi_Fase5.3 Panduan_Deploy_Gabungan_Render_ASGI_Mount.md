# Panduan Menggabungkan `app/` dan `frontend/` dalam Satu Proses untuk Deploy di Render (Opsi A — ASGI Mount)

## 1. Latar Belakang & Tujuan

Sejak Fase 4, proyek ini sengaja dipecah jadi dua aplikasi FastAPI yang terpisah:

- `app/` — backend API (JSON), menyimpan seluruh logic bisnis, RBAC, database.
- `frontend/` — klien HTTP biasa yang memanggil `app/` lewat `httpx`, lalu merender HTML.

Pemisahan ini benar secara arsitektur, tapi berarti **dua Web Service** kalau di-deploy terpisah di Render — dua kali biaya.

**Tujuan dokumen ini:** menjalankan kedua aplikasi dalam **satu proses `uvicorn`** (jadi **satu Web Service**, satu biaya), **tanpa menggabungkan kode sumbernya**. `app/` dan `frontend/` tetap dua folder independen yang tidak saling `import`. Yang digabung hanya *cara menjalankannya*.

Caranya: ASGI mounting dari Starlette — menempelkan dua instance `FastAPI()` yang berbeda ke satu instance pembungkus, masing-masing di path prefix berbeda.

## 2. Prinsip Desain yang Dipertahankan

| Prinsip | Status setelah perubahan |
|---|---|
| `app/` tidak tahu apa-apa soal tampilan (HTML, Jinja2) | ✅ Tetap, tidak ada satu baris pun di `app/` yang berubah |
| `frontend/` tidak tahu soal database/SQLAlchemy | ✅ Tetap, `frontend/` tetap hanya klien HTTP |
| Router → Service → Repository layering di `app/` | ✅ Tidak tersentuh |
| 41+ test di `tests/` tetap berlaku apa adanya | ✅ Test memanggil `app.main:app` langsung lewat `TestClient`, bukan lewat `server.py` — tidak terdampak sama sekali |
| Bisa dipisah lagi jadi 2 service kapan saja | ✅ Tinggal hapus `server.py`, deploy `app/` dan `frontend/` masing-masing seperti semula |

## 3. Perubahan Struktur Proyek

Hanya **satu file baru** ditambahkan di root, sejajar dengan `app/` dan `frontend/`:

```
koperasi-full/
├── app/                      ← TIDAK diubah
├── frontend/                 ← hanya 1 baris (API_URL) yang disesuaikan, lihat 4.2
├── alembic/
├── scripts/
├── tests/
├── requirements.txt          ← diubah: gabungan dependency app + frontend
├── server.py                 ← 🆕 BARU, entrypoint tunggal untuk deploy
└── .env
```

`frontend/requirements.txt` dan `app/`-nya sendiri **tidak dihapus** — biarkan tetap ada untuk dokumentasi dependency masing-masing, tapi yang benar-benar dipakai saat deploy adalah `requirements.txt` gabungan di root (lihat 4.4).

## 4. Langkah Implementasi

### 4.1 Buat entrypoint baru: `server.py`

File baru di **root proyek** (sejajar `app/` dan `frontend/`, bukan di dalam salah satunya):

```python
# server.py — entrypoint tunggal untuk deploy gabungan
from fastapi import FastAPI

from app.main import app as api_app
from frontend.main import app as web_app

app = FastAPI(
    title="Koperasi UB — Gabungan",
    docs_url=None,       # dokumentasi Swagger tetap bisa diakses lewat api_app di /api/docs
    redoc_url=None,
)

# Urutan mount penting: path yang lebih spesifik (/api) didaftarkan,
# sisanya (root "/") menangani semua yang tidak cocok /api — sama seperti
# prinsip "route statis sebelum dinamis" yang sudah dipegang di Fase 3.3.
app.mount("/api", api_app)
app.mount("/", web_app)
```

**Yang terjadi di baliknya:** setiap request ke `https://domain-kamu.com/api/...` diteruskan apa adanya ke `api_app` (backend `app/main.py`), dan prefix `/api` otomatis dibuang sebelum sampai ke router `app/`. Request ke path lain (`/login`, `/anggota`, `/petugas`, `/`) ditangani oleh `web_app` (`frontend/main.py`).

### 4.2 Sesuaikan `frontend/main.py` — hanya satu baris

Satu-satunya perubahan di kode yang sudah ada:

```python
# frontend/main.py — SEBELUM
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
```

```python
# frontend/main.py — SESUDAH
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000/api")
```

Kenapa ini tetap berupa request HTTP biasa (`httpx.request(...)`), bukan panggilan fungsi langsung: karena `api_app` dan `web_app` tetap dua aplikasi independen yang tidak saling `import`, panggilan lewat `127.0.0.1:$PORT/api/...` tetap valid — ini loopback ke proses yang sama, bukan ke server lain, jadi tidak ada biaya jaringan tambahan yang berarti. Seluruh fungsi (`api()`, `pesan()`, `extract_detail()`, dsb.) di `frontend/main.py` **tidak perlu diubah sama sekali**.

> Jangan ganti ini jadi memanggil fungsi service `app/` secara langsung (import silang) — itu akan mengembalikan kita ke masalah yang dihindari sejak awal: `frontend/` jadi tahu soal SQLAlchemy/Session, melanggar pemisahan yang sudah dibangun.

### 4.2.1 Perbaiki path `Jinja2Templates` di `frontend/main.py` (WAJIB, kalau tidak akan error `TemplateNotFound`)

```python
# frontend/main.py — SEBELUM
templates = Jinja2Templates(directory="templates")
```

```python
# frontend/main.py — SESUDAH
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))
```

**Kenapa ini wajib diubah:** `directory="templates"` adalah path **relatif terhadap current working directory (cwd) saat proses dijalankan**, bukan relatif terhadap lokasi file `frontend/main.py`.

- Sebelumnya kamu menjalankan `uvicorn main:app` dari dalam folder `frontend/` → cwd = `.../frontend` → `"templates"` ketemu di `.../frontend/templates` ✅
- Sekarang dijalankan lewat `uvicorn server:app` dari **root** proyek → cwd = root → `"templates"` dicari di `root/templates`, yang tidak ada (yang ada `root/frontend/templates`) ❌ → `jinja2.exceptions.TemplateNotFound: 'login.html' not found in search path: 'templates'`

Solusinya: jadikan path absolut berbasis lokasi file `frontend/main.py` itu sendiri, supaya tidak peduli dari direktori mana proses dijalankan. Tambahkan baris berikut **di bagian atas `frontend/main.py`**, sebelum baris `templates = Jinja2Templates(...)`:

```python
# frontend/main.py — tambahan, taruh setelah import os yang sudah ada
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
```

Dengan ini, `BASE_DIR` selalu merujuk ke folder `frontend/` itu sendiri — baik dijalankan langsung (`uvicorn main:app` dari dalam `frontend/`) maupun lewat `server.py` di root (`uvicorn server:app`). Kalau nanti ada `StaticFiles` untuk folder `static/` di `frontend/`, pakai pola yang sama:

```python
from fastapi.staticfiles import StaticFiles
app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
```

### 4.3 `app/main.py` — TIDAK diubah

Pastikan tidak ada satu baris pun yang disentuh di `app/`. Semua router (`auth`, `members`, `savings`, `audit`) tetap didaftarkan persis seperti sekarang lewat `app.include_router(...)` di dalam `app/main.py` miliknya sendiri.

### 4.4 Gabungkan `requirements.txt`

Karena sekarang **satu proses Python** menjalankan kode dari `app/` dan `frontend/` sekaligus, kedua daftar dependency harus digabung jadi satu `requirements.txt` di root:

```text
# requirements.txt (root) — gabungan app/requirements.txt + frontend/requirements.txt

# --- dari app/ ---
fastapi==0.163.1
uvicorn==0.54.0
sqlalchemy
psycopg2-binary
alembic
python-dotenv
pydantic-settings
passlib[bcrypt]
bcrypt==4.0.1
python-jose

# --- dari frontend/ ---
Jinja2==3.1.6
python-multipart==0.0.34
httpx2==2.16.2
```

> Samakan versi `fastapi` dan `uvicorn` di antara keduanya — kalau `app/requirements.txt` dan `frontend/requirements.txt` kamu punya versi berbeda untuk dua paket ini, pilih salah satu (disarankan versi yang lebih baru) supaya tidak ada konflik saat `pip install` satu `requirements.txt` gabungan.

### 4.5 Jalankan & uji secara lokal

Dari root proyek:

```bash
pip install -r requirements.txt
uvicorn server:app --reload --port 8000
```

Satu port (`8000`) sekarang melayani semuanya:

| URL | Ditangani oleh |
|---|---|
| `http://localhost:8000/` | `frontend/main.py` → `beranda()` → redirect `/login` |
| `http://localhost:8000/login` | `frontend/main.py` |
| `http://localhost:8000/anggota`, `/petugas` | `frontend/main.py` |
| `http://localhost:8000/api/auth/login` | `app/main.py` (backend asli) |
| `http://localhost:8000/api/members/pending` | `app/main.py` |
| `http://localhost:8000/api/docs` | Swagger UI backend (otomatis, dari `api_app`) |

**Checklist uji lokal sebelum deploy:**
- [ ] `alembic upgrade head` tetap dijalankan terhadap `app/` seperti biasa (migration tidak berubah).
- [ ] Login lewat `/login` → redirect ke `/petugas` atau `/anggota` sesuai role, sama seperti sebelumnya.
- [ ] Coba `curl http://localhost:8000/api/members/pending` tanpa token → harus `401` (membuktikan backend tetap terproteksi walau sudah di-mount).
- [ ] Buka `http://localhost:8000/api/docs` → Swagger UI backend harus tetap bisa diakses.

## 5. Deploy ke Render

### 5.1 Build Command

```bash
pip install -r requirements.txt
```

### 5.2 Start Command

```bash
uvicorn server:app --host 0.0.0.0 --port $PORT
```

> Render menyuntikkan variabel `$PORT` secara otomatis — jangan hardcode port di Start Command.

### 5.3 Environment Variables

Set di dashboard Render (Settings → Environment):

| Key | Value | Keterangan |
|---|---|---|
| `DATABASE_URL` | connection string Supabase/Postgres produksi | sama seperti sebelumnya, dipakai `app/` |
| `SECRET_KEY` | secret JWT | sama seperti sebelumnya |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `30` (atau sesuai kebutuhan) | sama seperti sebelumnya |
| `API_URL` | **tidak perlu di-set** | biarkan memakai default kode (`http://127.0.0.1:8000/api`) — `$PORT` dari Render otomatis dipakai `uvicorn`, dan karena ini loopback dalam satu proses, port `8000` di default kode perlu disesuaikan agar konsisten dengan `$PORT`, lihat catatan di bawah |

> **Catatan penting soal `API_URL` di produksi:** default `http://127.0.0.1:8000/api` di kode mengasumsikan port `8000`. Di Render, port sebenarnya datang dari `$PORT` (bisa beda-beda). Supaya aman, ubah baris di `frontend/main.py` agar membaca port secara dinamis:
>
> ```python
> # frontend/main.py
> _port = os.getenv("PORT", "8000")
> API_URL = os.getenv("API_URL", f"http://127.0.0.1:{_port}/api")
> ```
>
> Dengan begini, loopback call selalu menunjuk ke port yang benar-benar dipakai `uvicorn`, baik di lokal (`8000`) maupun di Render (`$PORT` berapa pun).

## 6. Dampak ke Hal yang Sudah Ada

### 6.1 Testing (pytest) — tidak terdampak

`tests/conftest.py` meng-import `app.main:app` secara langsung (`from app.main import app`) dan membungkusnya dengan `TestClient`. Ini **tidak melalui `server.py`**, jadi seluruh 41+ test yang sudah ada tetap jalan tanpa perubahan apa pun. `server.py` murni untuk keperluan deploy, bukan untuk testing.

### 6.2 CORS — tidak diperlukan

Karena `frontend/` dan `app/` sekarang berbagi origin yang sama (`https://domain-kamu.com`), tidak perlu menambahkan middleware CORS apa pun. Kalau sebelumnya kamu sempat menambahkan `CORSMiddleware` di `app/main.py` untuk mengakomodasi dua origin terpisah, itu sekarang boleh dilepas (opsional, tidak wajib — tidak masalah kalau dibiarkan).

### 6.3 Dokumentasi API (`/docs`)

Swagger UI backend tetap bisa diakses, hanya pindah path jadi `/api/docs` (bukan `/docs` di root), karena mounting otomatis menambahkan prefix ke semua route `api_app`, termasuk route bawaan FastAPI sendiri.

## 7. Checklist Verifikasi Sebelum Dianggap Selesai

- [ ] `server.py` dibuat di root, meng-import `api_app` dari `app.main` dan `web_app` dari `frontend.main`.
- [ ] `frontend/main.py`: `API_URL` disesuaikan memakai `/api` dan port dinamis dari `$PORT`.
- [ ] `frontend/main.py`: `Jinja2Templates(directory=...)` memakai `BASE_DIR` (path absolut), bukan `"templates"` (path relatif) — mencegah `TemplateNotFound` saat dijalankan lewat `server.py` dari root.
- [ ] `requirements.txt` root berisi gabungan dependency `app/` + `frontend/`, versi `fastapi`/`uvicorn` disamakan.
- [ ] Uji lokal: `uvicorn server:app --port 8000`, login, approve anggota, cek saldo — semua alur Fase 4 masih berfungsi lewat satu port.
- [ ] Render: Build Command `pip install -r requirements.txt`, Start Command `uvicorn server:app --host 0.0.0.0 --port $PORT`.
- [ ] Environment variables (`DATABASE_URL`, `SECRET_KEY`, dll) di-set di Render, **bukan** dibaca dari `.env` lokal yang ikut ter-commit.
- [ ] Seluruh test suite Docker (`docker-compose.test.yml`) tetap dijalankan terpisah seperti biasa — tidak terpengaruh perubahan ini.

## 8. Rencana Mundur (Rollback) Jika Nanti Dipisah Lagi

Kalau di kemudian hari budget memungkinkan untuk 2 service terpisah (misal karena beban trafik backend dan frontend sudah jauh berbeda dan perlu scaling independen):

1. Hapus `server.py` (atau biarkan saja, tidak dipakai).
2. Kembalikan `API_URL` di `frontend/main.py` ke URL publik backend yang sebenarnya (`https://api-koperasi.onrender.com`, bukan lagi `127.0.0.1`).
3. Deploy `app/` dan `frontend/` sebagai dua Web Service Render terpisah seperti rencana semula.
4. Tambahkan kembali `CORSMiddleware` di `app/main.py` karena sekarang origin-nya kembali berbeda.

Tidak ada kode yang perlu ditulis ulang dari nol — seluruh logic di `app/` dan `frontend/` tetap sama persis, karena sejak awal keduanya memang tidak pernah saling bergantung secara kode.