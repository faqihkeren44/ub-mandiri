# Rancangan Frontend Koperasi: FastAPI, Jinja, HTMX

Versi sederhana: satu folder `frontend/` yang memanggil API yang sudah ada. Folder `app/` tidak ditambah dan tidak diubah. Tujuannya hanya agar aplikasi bisa dibuka, dipakai, dan diuji orang dengan data dummy.

## 1. Cara kerja

```
Tester --> tunnel HTTPS --> frontend (port 3000) --> API app/ (port 8000) --> database uji
```

Frontend menyimpan token di cookie, lalu meneruskannya ke API sebagai Bearer token. Semua aturan bisnis dan izin tetap diperiksa oleh API.

## 2. Halaman

| Halaman | Isi | Endpoint API |
| --- | --- | --- |
| `/login` | Masuk | `POST /auth/login` |
| `/register` | Daftar anggota | `POST /members/register` |
| `/anggota` | Profil, saldo, riwayat | `/members/me`, `/savings/balance/me`, `/savings/history/me` |
| `/petugas` | Setujui atau tolak, setor atau tarik | `/members/pending`, `/members`, `/savings/deposit`, `/savings/withdraw` |

Daftar endpoint ini mengikuti roadmap. Cocokkan dengan `http://127.0.0.1:8000/docs` sebelum mulai.

## 3. Struktur folder

`frontend/` ditaruh **sejajar** dengan `app/` di root proyek yang sama — bukan di dalam `app/`, dan bukan menggantikan apa pun yang sudah ada:

```
koperasi-full/              <- root proyek yang sudah ada sejak Fase 1
├── app/                    <- TIDAK disentuh sama sekali, persis seperti sekarang
│   ├── main.py              (app FastAPI backend, berisi /auth, /members, /savings, dst)
│   ├── core/ models/ schemas/ repositories/ services/ routers/   (lihat roadmap Fase 1-3)
│   └── ...
├── alembic/
├── scripts/
├── tests/
├── requirements.txt         <- punya app/, TIDAK berubah (SQLAlchemy, alembic, psycopg2-binary, dst)
├── .env
│
└── frontend/                 🆕 folder BARU, sejajar dengan app/
    ├── main.py                 app FastAPI KEDUA yang terpisah — proses sendiri, port sendiri (3000)
    ├── requirements.txt        daftar paket sendiri, lebih ringan — lihat alasan di bawah
    └── templates/
        ├── base.html
        ├── login.html
        ├── register.html
        ├── anggota.html
        └── petugas.html
```

**Kenapa ada `main.py` kedua:** `frontend/main.py` bukan halaman yang "ditambahkan" ke app yang sudah ada — ini **aplikasi FastAPI yang sepenuhnya berbeda**, proses Python sendiri, dijalankan dengan perintah `uvicorn` sendiri (`uvicorn main:app --port 3000`, bandingkan dengan backend yang jalan lewat `uvicorn app.main:app --port 8000`). Isinya route berbeda total (`/login`, `/anggota`, `/petugas`), bukan `/auth`, `/members`, `/savings`. Dua proses ini saling bicara lewat HTTP biasa (`httpx`) seperti frontend bicara ke API pada umumnya — bukan dua bagian dari satu aplikasi yang sama.

**Kenapa ada `requirements.txt` kedua:** karena prosesnya terpisah, environment Python-nya pun sebaiknya terpisah (venv sendiri) — jadi butuh daftar dependency sendiri. Daftarnya jauh lebih ringan dari `requirements.txt` milik `app/` karena `frontend/` **tidak pernah** menyentuh database atau logic bisnis: tidak butuh `SQLAlchemy`, `psycopg2-binary`, `alembic`, `python-jose`, `passlib`/`bcrypt` — semua itu urusan `app/`. `frontend/` cuma butuh FastAPI untuk menyajikan halaman, Jinja2 untuk template, dan `httpx2` untuk memanggil API backend sebagai klien biasa.

Tampilan memakai Pico CSS dari CDN, jadi tidak perlu menulis CSS.

**Catatan versi:** `fastapi`, `uvicorn`, dan `Jinja2` disamakan persis dengan versi yang sudah terpasang dan terbukti jalan di `app/` (lihat `requirements.txt` backend) — frontend ini bukan proyek terpisah yang perlu versi "terbaru", cukup konsisten dengan yang sudah teruji. `httpx2` juga disamakan dengan versi yang sudah dipakai backend untuk testing (`TestClient`), supaya tidak ada dua versi berbeda dari paket yang sama di dua tempat. `python-multipart` dipakai versi terbaru stabil (`0.0.34`) karena paket ini tidak terikat ke versi FastAPI tertentu dan tidak dipakai di backend, jadi tidak ada versi acuan untuk disamakan.

Isi `frontend/requirements.txt`:

```
fastapi==0.163.1
uvicorn==0.54.0
Jinja2==3.1.6
python-multipart==0.0.34
httpx2==2.16.2
```

## 4. Inti `frontend/main.py`

```python
import os
from typing import Literal
import httpx2 as httpx  # paket terpasang bernama httpx2 (lihat requirements.txt); API dipakai lewat alias "httpx"
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from markupsafe import escape

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")
app = FastAPI(docs_url=None)
templates = Jinja2Templates(directory="templates")

def api(request, method, path, **kwargs):
    token = request.cookies.get("token")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return httpx.request(method, API_URL + path, headers=headers, timeout=15, **kwargs)

def extract_detail(response, default="Gagal"):
    try:
        detail = response.json().get("detail", default)
    except ValueError:
        return f"{default} (server tidak memberi detail error)"
    return detail[0]["msg"] if isinstance(detail, list) else detail

def pesan(response):
    if response.status_code == 401:
        return HTMLResponse("", headers={"HX-Redirect": "/login"})
    text = "Berhasil" if response.is_success else extract_detail(response)
    return HTMLResponse(f"<p>{escape(text)}</p>")

@app.get("/login")
def login_page(request: Request):
    info = "Pendaftaran berhasil. Menunggu persetujuan petugas." \
        if request.query_params.get("registered") else None
    return templates.TemplateResponse(request, "login.html", {"info": info})

@app.post("/login")
def login(request: Request, username: str = Form(), password: str = Form()):
    r = api(request, "POST", "/auth/login",
            json={"username": username, "password": password})
    if not r.is_success:
        return templates.TemplateResponse(
            request, "login.html", {"error": extract_detail(r)})
    token = r.json()["access_token"]
    check = httpx.get(API_URL + "/members/pending",
                      headers={"Authorization": f"Bearer {token}"})
    target = "/petugas" if check.is_success else "/anggota"
    response = RedirectResponse(target, status_code=303)
    response.set_cookie("token", token, httponly=True, samesite="strict",
                        secure=request.url.scheme == "https")
    return response

@app.get("/petugas")
def petugas(request: Request):
    pending = api(request, "GET", "/members/pending")
    members = api(request, "GET", "/members", params={"limit": 100})
    if pending.status_code == 401 or members.status_code == 401:
        return RedirectResponse("/login", status_code=303)
    if not pending.is_success or not members.is_success:
        return RedirectResponse("/anggota", status_code=303)
    return templates.TemplateResponse(request, "petugas.html", {
        "pending": pending.json(), "members": members.json()["items"]})

@app.post("/petugas/anggota/{member_id}/{aksi}")
def proses(request: Request, member_id: int, aksi: Literal["approve", "reject"]):
    return pesan(api(request, "POST", f"/members/{member_id}/{aksi}"))

@app.post("/petugas/transaksi")
def transaksi(request: Request, jenis: Literal["deposit", "withdraw"] = Form(),
              member_id: int = Form(), savings_type: str = Form(),
              amount: str = Form()):
    return pesan(api(request, "POST", f"/savings/{jenis}", json={
        "member_id": member_id, "savings_type": savings_type, "amount": amount}))
```

Route `/register`, `/`, `/anggota`, dan `/logout` ada di bagian 5.

## 5. Contoh template

`base.html`:

```html
<!doctype html>
<html lang="id">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Koperasi (uji)</title>
  <link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@picocss/pico@2.1.1/css/pico.min.css">
  <script src="https://cdn.jsdelivr.net/npm/htmx.org@2.0.9/dist/htmx.min.js"></script>
</head>
<body>
  <main class="container">
    <p><strong>Lingkungan uji. Jangan masukkan data asli.</strong></p>
    <div id="pesan" aria-live="polite"></div>
    {% block isi %}{% endblock %}
  </main>
</body>
</html>
```

`petugas.html`:

```html
{% extends "base.html" %}
{% block isi %}
<form method="post" action="/logout"><button>Keluar</button></form>
<h2>Menunggu persetujuan</h2>
{% for m in pending %}
  <p>{{ m.full_name }}
    <button hx-post="/petugas/anggota/{{ m.id }}/approve" hx-target="#pesan">Setujui</button>
    <button hx-post="/petugas/anggota/{{ m.id }}/reject" hx-target="#pesan">Tolak</button>
  </p>
{% else %}
  <p>Tidak ada pendaftaran baru.</p>
{% endfor %}

<h2>Transaksi</h2>
<form hx-post="/petugas/transaksi" hx-target="#pesan" hx-disabled-elt="find button">
  <select name="member_id">
    {% for m in members if m.status == "ACTIVE" %}
      <option value="{{ m.id }}">{{ m.full_name }}</option>
    {% endfor %}
  </select>
  <select name="jenis">
    <option value="deposit">Setor</option>
    <option value="withdraw">Tarik</option>
  </select>
  <select name="savings_type">
    <option>POKOK</option><option>WAJIB</option><option>SUKARELA</option>
  </select>
  <input name="amount" type="number" min="1" step="1" required>
  <button>Simpan</button>
</form>

<h2>Saldo &amp; Riwayat Anggota</h2>
<table>
  <thead>
    <tr><th>Nama</th><th>No. Anggota</th><th>Aksi</th></tr>
  </thead>
  <tbody>
    {% for m in members if m.status == "ACTIVE" %}
    <tr>
      <td>{{ m.full_name }}</td>
      <td>{{ m.member_number or "-" }}</td>
      <td>
        <button
          type="button"
          hx-get="/petugas/anggota/{{ m.id }}/ringkasan"
          hx-trigger="click"
          hx-target="#detail-anggota"
        >
          Lihat Saldo &amp; Riwayat
        </button>
      </td>
    </tr>
    {% else %}
    <tr><td colspan="3">Belum ada anggota aktif.</td></tr>
    {% endfor %}
  </tbody>
</table>

<div id="detail-anggota" aria-live="polite"></div>
{% endblock %}
```

`login.html`:

```html
{% extends "base.html" %}
{% block isi %}
<h2>Masuk</h2>
{% if info %}<p>{{ info }}</p>{% endif %}
{% if error %}<p role="alert">{{ error }}</p>{% endif %}
<form method="post" action="/login">
  <label>Nomor identitas atau username
    <input name="username" autocomplete="username" required>
  </label>
  <label>Password
    <input name="password" type="password" autocomplete="current-password" required>
  </label>
  <button>Masuk</button>
</form>
<p>Belum punya akun? <a href="/register">Daftar anggota</a></p>
{% endblock %}
```

`register.html`:

```html
{% extends "base.html" %}
{% block isi %}
<h2>Daftar anggota</h2>
{% if error %}<p role="alert">{{ error }}</p>{% endif %}
<form method="post" action="/register">
  <label>Nama lengkap
    <input name="full_name" maxlength="100" autocomplete="name" required>
  </label>
  <label>Nomor identitas (gunakan angka fiktif)
    <input name="identity_number" maxlength="20" inputmode="numeric" required>
  </label>
  <label>Password
    <input name="password" type="password" autocomplete="new-password" required>
  </label>
  <button>Daftar</button>
</form>
<p>Sudah punya akun? <a href="/login">Masuk</a></p>
{% endblock %}
```

Route untuk pendaftaran, tambahkan di `frontend/main.py`:

```python
@app.get("/register")
def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html")

@app.post("/register")
def register(request: Request, full_name: str = Form(),
             identity_number: str = Form(), password: str = Form()):
    r = api(request, "POST", "/members/register", json={
        "full_name": full_name, "identity_number": identity_number,
        "password": password})
    if not r.is_success:
        return templates.TemplateResponse(
            request, "register.html", {"error": extract_detail(r, "Gagal mendaftar")})
    # Redirect (bukan render langsung) supaya refresh (F5) tidak mengirim ulang
    # POST /members/register yang sama — pola Post-Redirect-Get.
    return RedirectResponse("/login?registered=1", status_code=303)
```

`anggota.html`:

```html
{% extends "base.html" %}
{% block isi %}
<form method="post" action="/logout"><button>Keluar</button></form>
<h2>Halo, {{ profil.full_name }}</h2>
{% set label_status = "Aktif" if profil.status == "ACTIVE" else "Belum teraktivasi (" ~ profil.status ~ ")" %}
<p>Nomor anggota: {{ profil.member_number or "belum ada" }} — Status: <strong>{{ label_status }}</strong></p>

{% if profil.status != "ACTIVE" %}
  <p role="alert">Akun keanggotaan Anda belum teraktivasi. Menunggu persetujuan petugas.</p>
{% endif %}

<h3>Saldo</h3>
<table>
  {% for jenis, jumlah in saldo.items() %}
  <tr><td>{{ jenis }}</td>
      <td>{{ jumlah | rupiah if jumlah is not none else "Tidak bisa dimuat" }}</td></tr>
  {% endfor %}
</table>

<h3>Riwayat</h3>
{% if riwayat is none %}
  <p>Riwayat tidak bisa dimuat.</p>
{% elif not riwayat %}
  <p>Belum ada transaksi.</p>
{% else %}
  <table>
    {% for t in riwayat %}
    <tr><td>{{ t.created_at[:10] }}</td><td>{{ t.savings_type }}</td>
        <td>{{ "Setor" if t.transaction_type == "DEPOSIT" else "Tarik" }}</td>
        <td>{{ t.amount | rupiah }}</td></tr>
    {% endfor %}
  </table>
{% endif %}
{% endblock %}
```

Route sisanya, tambahkan di `frontend/main.py`:

```python
from decimal import Decimal

def rupiah(value):
    return "Rp" + f"{int(Decimal(str(value))):,}".replace(",", ".")

templates.env.filters["rupiah"] = rupiah

@app.get("/")
def beranda():
    return RedirectResponse("/login")

@app.post("/logout")
def logout():
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie("token")
    return response

@app.get("/anggota")
def anggota(request: Request):
    profil = api(request, "GET", "/members/me")
    if profil.status_code == 401:
        return RedirectResponse("/login", status_code=303)
    if not profil.is_success:
        return templates.TemplateResponse(
            request, "login.html", {"error": extract_detail(profil)})

    saldo = {}
    for jenis in ("POKOK", "WAJIB", "SUKARELA"):
        r = api(request, "GET", "/savings/balance/me",
                params={"savings_type": jenis})
        saldo[jenis] = r.json()["balance"] if r.is_success else None

    r = api(request, "GET", "/savings/history/me")
    return templates.TemplateResponse(request, "anggota.html", {
        "profil": profil.json(), "saldo": saldo,
        "riwayat": r.json() if r.is_success else None})
```

Untuk route lihat rincian saldo anggota, tambahkan di `frontend/main.py`:

```
def ambil_rincian_saldo(request: Request, path: str):
    rincian = {}
    total = Decimal("0")
    ada_gagal = False

    for jenis in ("POKOK", "WAJIB", "SUKARELA"):
        r = api(request, "GET", path, params={"savings_type": jenis})
        if r.is_success:
            nilai = Decimal(str(r.json()["balance"]))
            rincian[jenis] = nilai
            total += nilai
        else:
            rincian[jenis] = None
            ada_gagal = True

    return rincian, (None if ada_gagal else total)


@app.get("/petugas/anggota/{member_id}/ringkasan", response_class=HTMLResponse)
def ringkasan_anggota_petugas(request: Request, member_id: int):
    rincian_saldo, total_saldo = ambil_rincian_saldo(
        request, f"/savings/balance/{member_id}"
    )
    if any(rincian_saldo[j] is None for j in rincian_saldo):
        # Cek apakah unauthorized
        cek = api(request, "GET", f"/savings/balance/{member_id}", params={"savings_type": "POKOK"})
        if cek.status_code == 401:
            return HTMLResponse("", headers={"HX-Redirect": "/login"})
        if cek.status_code == 403:
            return HTMLResponse("<p>Tidak punya izin melihat saldo anggota.</p>", status_code=403)

    hist = api(request, "GET", f"/savings/history/{member_id}", params={"limit": 50, "offset": 0})
    if hist.status_code == 401:
        return HTMLResponse("", headers={"HX-Redirect": "/login"})

    riwayat = hist.json() if hist.is_success else None
    return templates.TemplateResponse(
        request,
        "petugas_detail_anggota.html",
        {
            "member_id": member_id,
            "rincian_saldo": rincian_saldo,
            "total_saldo": total_saldo,
            "riwayat": riwayat,
            "riwayat_error": None if hist.is_success else extract_detail(hist, "Riwayat tidak bisa dimuat"),
        },
    )
```

## 6. Menjalankan dan membagikan

1. Buat project database khusus uji — **database baru yang masih kosong**, bukan database dev yang sudah kamu pakai sepanjang Fase 1–3.2, dan **bukan** `test-db` milik `docker-compose.test.yml` Fase 2.1 (itu khusus `pytest` otomatis — salah satu testnya mengasumsikan tabel `users`/`members` kosong, jadi akan gagal kalau kamu isi data manual lewat frontend ke container yang sama). Jangan pakai database berisi data sungguhan. Paling sederhana, pakai satu container Postgres lokal terpisah:

```bash
docker run -d \
  --name koperasi-demo-db \
  -e POSTGRES_DB=koperasi_demo \
  -e POSTGRES_USER=koperasi_demo \
  -e POSTGRES_PASSWORD=demo_only_password \
  -p 55433:5432 \
  postgres:16-alpine
```

atau agar bisa copy paste langsung di cmd, gunakan ini:

```bash
docker run -d --name koperasi-demo-db -e POSTGRES_DB=koperasi_demo -e POSTGRES_USER=koperasi_demo -e POSTGRES_PASSWORD=demo_only_password -p 55433:5432 postgres:16-alpine
```

   Tidak perlu flag `-v` (volume) — sengaja, supaya datanya hilang total begitu container dihapus nanti. `DATABASE_URL`-nya: `postgresql+psycopg2://koperasi_demo:demo_only_password@localhost:55433/koperasi_demo`. Setelah sesi testing selesai: `docker stop koperasi-demo-db && docker rm koperasi-demo-db`.
2. Di terminal API, set `DATABASE_URL` ke database uji tadi, lalu jalankan `alembic upgrade head`, `python scripts/seed_superadmin.py`, dan `uvicorn app.main:app --port 8000`.

   > Ketiga perintah ini bukan menulis kode baru — scriptnya sudah ada sejak fase sebelumnya. Yang perlu diulang adalah **aksinya**, karena database di Langkah 1 masih kosong: belum ada satu tabel pun (`alembic upgrade head`) dan belum ada satu akun pun (`seed_superadmin.py`). Kalau kamu lebih suka langsung pakai database dev yang sudah ada (sudah bermigrasi, sudah ada SUPERADMIN), lewati Langkah 1–2 ini dan langsung jalankan `uvicorn app.main:app --port 8000` dengan `DATABASE_URL` yang sudah ada di `.env` kamu — trade-off-nya, data dummy dari tester akan bercampur dengan data yang sudah kamu buat sendiri selama development.
3. **Verifikasi urutan route sebelum lanjut** (bug route statis vs dinamis di `app/routers/members.py`, lihat Fase 3.3 bagian 1.2). Login dulu sebagai SUPERADMIN lewat `http://127.0.0.1:8000/docs` untuk dapat `access_token`, lalu jalankan:

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8000/members/pending \
  -H "Authorization: Bearer <access_token SUPERADMIN>"
```

   Harus `200`. Kalau hasilnya `403`, route `/{member_id}` masih didaftarkan sebelum `/pending` — perbaiki urutannya dulu di `app/routers/members.py` sebelum lanjut, karena kalau dibiarkan, login sebagai petugas di frontend akan salah terdeteksi sebagai anggota biasa (lihat bagian 4, fungsi `login()`).
4. Menurut roadmap, anggota belum punya izin melihat saldo. Masuk ke klien Postgres (`psql`), lalu jalankan SQL ini di database uji:

```sql
INSERT INTO role_permissions (role_id, permission_id)
SELECT r.id, p.id FROM roles r, permissions p
WHERE r.code = 'ANGGOTA' AND p.code = 'savings.view_own'
ON CONFLICT DO NOTHING;
```

atau

```bash
docker exec -it koperasi-demo-db psql -U koperasi_demo -d koperasi_demo -c "INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r, permissions p WHERE r.code = 'ANGGOTA' AND p.code = 'savings.view_own' ON CONFLICT DO NOTHING;"
```

   > Aman dijalankan langsung tanpa mengubah `app/models/role.py` atau file lain — `role_permissions` cuma tabel pivot (dua kolom FK, tanpa logic apa pun menempel), jadi `INSERT` ini cuma menambah **data**, bukan mengubah skema. `require_permission()` meng-query tabel ini tiap request (bukan cache), jadi efeknya langsung aktif tanpa restart server. `ON CONFLICT DO NOTHING` membuatnya aman dijalankan berkali-kali. Satu syarat: harus dijalankan **setelah** `alembic upgrade head` (Langkah 2) — `SELECT`-nya bergantung pada baris role `ANGGOTA` dan permission `savings.view_own` yang datang dari migration; kalau dijalankan lebih dulu, `SELECT` kosong dan `INSERT` diam-diam tidak melakukan apa-apa, tanpa error. Catatan jangka panjang: karena ini bukan bagian dari riwayat migration Alembic, tiap kali kamu bikin database test baru (Langkah 1), SQL ini perlu dijalankan ulang manual — kalau nanti ini mau jadi permanen, lebih tepat dipindah jadi migration `bulk_insert` resmi, konsisten dengan pola Fase 3 Langkah 2.

5. Di terminal kedua: masuk ke `frontend/`, jalankan `pip install -r requirements.txt`, lalu `uvicorn main:app --port 3000`.
6. Di terminal ketiga: `cloudflared tunnel --url http://localhost:3000` (pasang `cloudflared` dulu). Bagikan URL HTTPS yang muncul.
7. Jika sudah selesai melakukan testing, jalankan ini untuk menghentikan dan menghapus:

```bash
docker stop koperasi-demo-db
docker rm koperasi-demo-db
```

Hanya frontend yang dibuka ke luar. API tetap di laptopmu. Laptop harus menyala selama pengujian, dan tunnel dimatikan setelah selesai.

## 7. Yang diuji tester

1. Daftar anggota baru.
2. Petugas menyetujui anggota itu.
3. Petugas mencatat setoran sukarela, lalu anggota mengecek saldo.
4. Coba tarik melebihi saldo dan tarik simpanan wajib.

Laporan temuan cukup berisi: perangkat, langkah, yang diharapkan, yang terjadi, dan tangkapan layar.

**Batasan:** versi ini hanya untuk pengujian. Belum ada pembatasan percobaan login atau pencegahan transaksi ganda.
