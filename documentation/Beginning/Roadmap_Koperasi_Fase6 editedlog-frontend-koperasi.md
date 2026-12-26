# EditedLog — Panduan, Audit, dan Kode Final Frontend Koperasi

Dokumen ini merangkum seluruh percakapan, hasil audit, keputusan arsitektur, revisi kode terbaru, troubleshooting lokal, hingga script pengujian dengan database sementara untuk folder `frontend/` Koperasi Usaha Bersama Mandiri Sejahtera.

---

## 1. Rencana Struktur Folder `frontend/`

Dengan menerapkan prinsip **KISS**, **DRY**, dan **Separation of Concerns**, `frontend/` berperan sebagai klien HTTP murni ke `/api` (tidak meniru layer `repositories/` atau `services/` dari backend `app/`).

```text
frontend/
├── config.py                     # Sumber tunggal: BASE_DIR, TEMPLATES_DIR, STATIC_DIR, API_URL, Jinja2Templates + filter rupiah
├── deps.py                       # Helper HTTP bersama: api(), extract_detail(), pesan(), ambil_rincian_saldo()
├── api_client.py                 # Wrapper HTTP alternatif dari Tahap 1 (request_api, extract_detail, htmx_message)
├── main.py                       # Setup FastAPI, mount /static, register router, halaman publik & autentikasi
├── requirements.txt              # Menggunakan httpx2==2.16.2
├── routers/
│   ├── __init__.py
│   ├── anggota.py                # /anggota, /anggota/pengajuan (HTMX), /anggota/pengajuan/daftar (HTMX)
│   └── petugas.py                # /petugas, approval anggota, hapus anggota, transaksi loket, validasi pengajuan, audit-logs
├── static/                       # Wajib ada sebelum StaticFiles di-mount (dibuat otomatis jika belum ada)
└── templates/
    ├── index.html                # Beranda publik (/)
    ├── privacy_policy.html       # Kebijakan privasi (/privacy_policy)
    ├── login.html                # Form masuk (/login) — mandiri tanpa base.html
    ├── register.html             # Form pendaftaran anggota (/register) — mandiri tanpa base.html
    ├── anggota.html              # Dashboard anggota (/anggota) + HTMX pengajuan mandiri
    ├── petugas.html              # Dashboard operasional petugas (/petugas) + HTMX aktif
    └── petugas_detail_anggota.html # Partial HTMX detail saldo & riwayat anggota
```

**Catatan kerapian:** Folder mockup `stitch_sistem_koperasi_mandiri_sejahtera/` sebaiknya dipindahkan ke `documentation/design_stitch/` agar `frontend/` hanya berisi kode runtime.

---

## 2. Ringkasan Audit & Keputusan Arsitektur

1. **Klien HTTP Murni (`server.py`):**
   * `server.py` menggabungkan backend dan frontend via ASGI mount: `app.mount("/api", api_app)` dan `app.mount("/", web_app)`.
   * `frontend/` hanya berkomunikasi lewat HTTP menggunakan **`httpx2==2.16.2`** (`import httpx2 as httpx`) dan tidak boleh meng-import kode dari `app/`.
2. **Satu Sumber Kebenaran (`frontend/config.py`):**
   * `frontend/config.py` menjadi pusat `BASE_DIR`, `TEMPLATES_DIR`, `STATIC_DIR`, `API_URL`, instance `templates` (`Jinja2Templates`), dan pendaftaran filter `rupiah`.
   * `frontend/main.py` dan `frontend/routers/*.py` mengimpor `templates` dari `frontend.config` agar filter `rupiah` selalu terdaftar di semua halaman.
3. **Evaluasi Redirect Login Berbasis Permission (`RBAC`):**
   * Pada audit awal, ditemukan bahwa pengecekan `GET /members/pending` saja tidak mencakup **`BENDAHARA`** karena `BENDAHARA` tidak memiliki `members.view_pending`.
   * *Solusi yang direkomendasikan di Tahap 1:* probe ringan ke `GET /members?limit=1` dan `GET /audit-logs?limit=1`; jika salah satu `200 OK` arahkan ke `/petugas`, jika keduanya `403` arahkan ke `/anggota`, dan jika `401` arahkan ke `/login`.
   * *Catatan pada `main.py` versi terbaru:* fungsi `login()` masih menggunakan `GET /members/pending` untuk pengecekan cepat ke `/petugas`. Pastikan jika akun `BENDAHARA` diuji, pengecekan diarahkan ke endpoint yang dapat diakses `BENDAHARA`.
4. **Pemetaan Mockup Stitch terhadap Backend (`app/`):**
   * `dashboard_utama_landing_page` $\rightarrow$ `templates/index.html` (link statis diganti route FastAPI, tanpa angka statistik dummy).
   * `autentikasi_masuk_daftar` $\rightarrow$ `templates/login.html` & `templates/register.html` (gaya kartu selaras `code.html`, standalone tanpa ketergantungan `base.html`).
   * `dashboard_anggota` $\rightarrow$ `templates/anggota.html`.
   * `dashboard_*` (`bendahara`, `sekretaris`, `ketua_pengurus`, `pengawas`, `superadmin`) $\rightarrow$ satu `templates/petugas.html` & partial `templates/petugas_detail_anggota.html`.
   * Modul tanpa endpoint backend (`modul_laporan_keuangan`, `pengaturan_tampilan_utama`, `pemeliharaan_sistem`) ditunda (prinsip **YAGNI**).

---

## 3. Kode & Penjelasan Masing-Masing File Backend-Proxy (`frontend/*.py`)

### 3.1 `frontend/config.py`

Sumber kebenaran tunggal untuk konfigurasi path (`BASE_DIR`, `TEMPLATES_DIR`, `STATIC_DIR`), `API_URL`, instance `Jinja2Templates`, dan pendaftaran filter `rupiah`.

```python
import os
from decimal import Decimal

from fastapi.templating import Jinja2Templates

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, "templates")
STATIC_DIR = os.path.join(BASE_DIR, "static")

_port = os.getenv("PORT", "8000")
API_URL = os.getenv("API_URL", f"http://127.0.0.1:{_port}/api").rstrip("/")

templates = Jinja2Templates(directory=TEMPLATES_DIR)


def format_rupiah(value: Decimal | int | float | str | None) -> str:
    """Format nilai numerik menjadi format Rupiah tanpa desimal (contoh: Rp150.000)."""
    if value is None:
        return "-"
    amount = int(Decimal(str(value)))
    return "Rp" + f"{amount:,}".replace(",", ".")


templates.env.filters["rupiah"] = format_rupiah
```

### 3.2 `frontend/deps.py`

Menyimpan utilitas HTTP bersama yang dipakai oleh `main.py` dan `routers/*.py`: `api()` (mengirim request ke backend dengan Bearer token dari cookie), `extract_detail()` (mengambil pesan error JSON FastAPI), `pesan()` (respons fragmen HTMX aman dengan `HX-Redirect` saat `401`), dan `ambil_rincian_saldo()` untuk 3 jenis simpanan (`POKOK`, `WAJIB`, `SUKARELA`).

```python
import os
from decimal import Decimal

import httpx2 as httpx
from fastapi import Request
from fastapi.responses import HTMLResponse
from markupsafe import escape

_port = os.getenv("PORT", "8000")
API_URL = os.getenv("API_URL", f"http://127.0.0.1:{_port}/api")

SAVINGS_TYPES = ("POKOK", "WAJIB", "SUKARELA")


def api(request: Request, method: str, path: str, **kwargs):
    token = request.cookies.get("token")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return httpx.request(method, API_URL + path, headers=headers, timeout=15, **kwargs)


def extract_detail(response, default: str = "Gagal") -> str:
    try:
        detail = response.json().get("detail", default)
    except ValueError:
        return f"{default} (server tidak memberi detail error)"
    if isinstance(detail, list) and detail:
        return detail[0].get("msg", default)
    return str(detail)


def pesan(response, success_text: str = "Berhasil") -> HTMLResponse:
    if response.status_code == 401:
        return HTMLResponse("", headers={"HX-Redirect": "/login"})
    text = success_text if response.is_success else extract_detail(response)
    return HTMLResponse(f"<p>{escape(text)}</p>")


def ambil_rincian_saldo(request: Request, path: str):
    rincian = {}
    total = Decimal("0")
    ada_gagal = False

    for jenis in SAVINGS_TYPES:
        r = api(request, "GET", path, params={"savings_type": jenis})
        if r.is_success:
            nilai = Decimal(str(r.json()["balance"]))
            rincian[jenis] = nilai
            total += nilai
        else:
            rincian[jenis] = None
            ada_gagal = True

    return rincian, (None if ada_gagal else total)
```

### 3.3 `frontend/api_client.py`

Wrapper HTTP alternatif dari Tahap 1 (`request_api`, `extract_detail`, `htmx_message`). Disediakan sebagai referensi/pendamping awal sebelum pemisahan router ke `deps.py`.

```python
from typing import Any

import httpx2 as httpx
from fastapi import Request
from fastapi.responses import HTMLResponse
from markupsafe import escape

from frontend.config import API_URL


def request_api(
    request: Request,
    method: str,
    path: str,
    token: str | None = None,
    **kwargs: Any,
) -> httpx.Response:
    """Kirim request HTTP ke backend API menggunakan token dari cookie atau argumen eksplisit."""
    bearer = token or request.cookies.get("token")
    headers: dict[str, str] = dict(kwargs.pop("headers", {}) or {})
    if bearer:
        headers.setdefault("Authorization", f"Bearer {bearer}")

    normalized_path = path if path.startswith("/") else f"/{path}"
    url = f"{API_URL}{normalized_path}"
    return httpx.request(method, url, headers=headers, timeout=15.0, **kwargs)


def extract_detail(response: httpx.Response, default: str = "Gagal memproses permintaan.") -> str:
    """Ekstrak pesan error yang aman dari respons JSON FastAPI/AppError."""
    try:
        payload = response.json()
    except ValueError:
        return f"{default} (respons server tidak valid)"

    detail = payload.get("detail", default) if isinstance(payload, dict) else default
    if isinstance(detail, list) and detail:
        first = detail[0]
        if isinstance(first, dict) and "msg" in first:
            return str(first["msg"])
    return str(detail)


def htmx_message(response: httpx.Response, success_text: str = "Berhasil.") -> HTMLResponse:
    """Bangun fragmen HTML aman untuk target HTMX, termasuk redirect otomatis saat 401."""
    if response.status_code == 401:
        return HTMLResponse("", status_code=401, headers={"HX-Redirect": "/login"})

    message = success_text if response.is_success else extract_detail(response)
    css_class = "alert alert-success" if response.is_success else "alert alert-error"
    return HTMLResponse(f'<div class="{css_class}">{escape(message)}</div>')
```

### 3.4 `frontend/main.py` (Versi Terbaru)

Setup aplikasi FastAPI, memastikan folder `static` ada sebelum me-mount `StaticFiles`, mendaftarkan router `anggota` dan `petugas`, serta menyediakan halaman publik (`/`, `/privacy_policy`) dan autentikasi (`/login`, `/logout`, `/register`).

```python
import os
from datetime import datetime

import httpx2 as httpx
from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from frontend.config import API_URL, STATIC_DIR, format_rupiah, templates
from frontend.deps import extract_detail
from frontend.routers import anggota as anggota_router
from frontend.routers import petugas as petugas_router

app = FastAPI(docs_url=None)
app.state.templates = templates
templates.env.filters["rupiah"] = format_rupiah

os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

app.include_router(anggota_router.router)
app.include_router(petugas_router.router)


@app.get("/")
def beranda(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {"current_year": datetime.now().year},
    )


@app.get("/privacy_policy")
def privacy_policy(request: Request):
    return templates.TemplateResponse(
        request,
        "privacy_policy.html",
        {"current_year": datetime.now().year},
    )


@app.get("/login")
def login_page(request: Request):
    info = (
        "Pendaftaran berhasil. Menunggu persetujuan petugas."
        if request.query_params.get("registered")
        else None
    )
    return templates.TemplateResponse(request, "login.html", {"info": info})


@app.post("/login")
def login(request: Request, username: str = Form(), password: str = Form()):
    r = httpx.post(
        f"{API_URL}/auth/login",
        json={"username": username, "password": password},
        timeout=15.0,
    )
    if not r.is_success:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": extract_detail(r, "Username atau password salah.")},
        )

    token = r.json()["access_token"]
    check = httpx.get(
        f"{API_URL}/members/pending",
        headers={"Authorization": f"Bearer {token}"},
        timeout=15.0,
    )
    target = "/petugas" if check.is_success else "/anggota"
    response = RedirectResponse(target, status_code=303)
    response.set_cookie(
        "token",
        token,
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
    )
    return response


@app.post("/logout")
def logout():
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie("token")
    return response


@app.get("/register")
def register_page(request: Request):
    return templates.TemplateResponse(request, "register.html")


@app.post("/register")
def register(
    request: Request,
    full_name: str = Form(),
    identity_number: str = Form(),
    password: str = Form(),
):
    r = httpx.post(
        f"{API_URL}/members/register",
        json={
            "full_name": full_name,
            "identity_number": identity_number,
            "password": password,
        },
        timeout=15.0,
    )
    if not r.is_success:
        return templates.TemplateResponse(
            request,
            "register.html",
            {"error": extract_detail(r, "Gagal mendaftar")},
        )
    return RedirectResponse("/login?registered=1", status_code=303)
```

### 3.5 `frontend/routers/anggota.py` (Versi Terbaru dengan HTMX)

Menangani dashboard `/anggota`, pengiriman pengajuan mandiri `/anggota/pengajuan` via HTMX tanpa berpindah ke halaman polos, dan fragmen `/anggota/pengajuan/daftar` untuk memperbarui daftar status pengajuan secara otomatis.

```python
from typing import Literal

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from markupsafe import escape

from frontend.config import format_rupiah, templates
from frontend.deps import ambil_rincian_saldo, api, extract_detail

router = APIRouter(tags=["frontend-anggota"])


@router.get("/anggota")
def halaman_anggota(request: Request):
    profil = api(request, "GET", "/members/me")
    if profil.status_code == 401:
        return RedirectResponse("/login", status_code=303)
    if not profil.is_success:
        return templates.TemplateResponse(
            request,
            "login.html",
            {"error": extract_detail(profil)},
        )

    rincian_saldo, total_saldo = ambil_rincian_saldo(request, "/savings/balance/me")
    riwayat = api(request, "GET", "/savings/history/me", params={"limit": 20, "offset": 0})
    pengajuan = api(request, "GET", "/savings/requests/me", params={"skip": 0, "limit": 20})

    return templates.TemplateResponse(
        request,
        "anggota.html",
        {
            "profil": profil.json(),
            "saldo": rincian_saldo,
            "total_saldo": total_saldo,
            "riwayat": riwayat.json() if riwayat.is_success else [],
            "pengajuan": pengajuan.json() if pengajuan.is_success else [],
        },
    )


@router.post("/anggota/pengajuan", response_class=HTMLResponse)
def ajukan_transaksi_mandiri(
    request: Request,
    jenis: Literal["deposit", "withdraw"] = Form(),
    savings_type: Literal["POKOK", "WAJIB", "SUKARELA"] = Form(),
    amount: str = Form(),
):
    # Endpoint backend tidak menerima member_id; identitas selalu diambil dari token
    r = api(
        request,
        "POST",
        f"/savings/{jenis}/me",
        json={"savings_type": savings_type, "amount": amount},
    )
    if r.status_code == 401:
        return HTMLResponse("", status_code=401, headers={"HX-Redirect": "/login"})

    if r.is_success:
        teks_sukses = (
            "Pengajuan tercatat (status: PENDING — menunggu validasi petugas)."
            if r.status_code == 202
            else "Pengajuan transaksi berhasil diproses."
        )
        return HTMLResponse(
            f'<div class="p-3 rounded bg-[#9DF2B6] text-[#00391C] text-xs font-semibold">'
            f"{escape(teks_sukses)}"
            f"</div>"
        )

    return HTMLResponse(
        f'<div class="p-3 rounded bg-[#FFDAD6] text-[#93000A] text-xs font-semibold">'
        f"{escape(extract_detail(r, 'Gagal mengirim pengajuan transaksi.'))}"
        f"</div>"
    )


@router.get("/anggota/pengajuan/daftar", response_class=HTMLResponse)
def daftar_pengajuan_saya(request: Request):
    pengajuan = api(request, "GET", "/savings/requests/me", params={"skip": 0, "limit": 20})
    if pengajuan.status_code == 401:
        return HTMLResponse("", status_code=401, headers={"HX-Redirect": "/login"})
    if not pengajuan.is_success:
        return HTMLResponse(
            f'<p class="text-xs text-[#BA1A1A]">{escape(extract_detail(pengajuan, "Gagal memuat daftar pengajuan."))}</p>'
        )

    items = pengajuan.json()
    if not items:
        return HTMLResponse('<p class="text-xs text-[#444652]">Belum ada pengajuan transaksi.</p>')

    cards = []
    for req in items:
        status = str(req.get("status", "PENDING"))
        if status == "APPROVED":
            badge_cls = "bg-[#9DF2B6] text-[#00391C]"
        elif status == "REJECTED":
            badge_cls = "bg-[#FFDAD6] text-[#93000A]"
        else:
            badge_cls = "bg-[#FEF3C7] text-[#78350F]"

        alasan_html = ""
        if req.get("reject_reason"):
            alasan_html = (
                f'<p class="text-[#BA1A1A] mt-0.5">Alasan: {escape(str(req["reject_reason"]))}</p>'
            )

        nominal_raw = req.get("amount", 0)
        cards.append(
            f'<div class="p-2.5 rounded bg-[#F4F3FC] border border-[#C4C6D4] flex items-center justify-between gap-2">'
            f"<div>"
            f'<p class="font-semibold text-[#1A1B21]">{escape(str(req.get("transaction_type", "")))} &bull; {escape(str(req.get("savings_type", "")))}</p>'
            f'<p class="font-mono text-[#1A1B21]">{escape(format_rupiah(nominal_raw))}</p>'
            f"{alasan_html}"
            f"</div>"
            f'<span class="px-2 py-0.5 rounded-full font-semibold {badge_cls}">{escape(status)}</span>'
            f"</div>"
        )

    return HTMLResponse("".join(cards))
```

### 3.6 `frontend/routers/petugas.py` (Versi Terbaru)

Menangani dashboard `/petugas`, persetujuan/penolakan & hapus anggota, transaksi loket, validasi pengajuan (`approve`/`reject`), partial ringkasan saldo anggota, dan partial tabel `/petugas/audit-logs`.

```python
from typing import Literal

from fastapi import APIRouter, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from markupsafe import escape

from frontend.config import templates
from frontend.deps import ambil_rincian_saldo, api, extract_detail, pesan

router = APIRouter(tags=["frontend-petugas"])


@router.get("/petugas")
def halaman_petugas(
    request: Request,
    search: str | None = None,
    audit_entity: str | None = None,
    audit_action: str | None = None,
):
    pending = api(request, "GET", "/members/pending")
    members_params = {"skip": 0, "limit": 100}
    if search and search.strip():
        members_params["search"] = search.strip()
    members = api(request, "GET", "/members", params=members_params)

    if pending.status_code == 401 or members.status_code == 401:
        return RedirectResponse("/login", status_code=303)
    if not pending.is_success or not members.is_success:
        return RedirectResponse("/anggota", status_code=303)

    req_pending = api(request, "GET", "/savings/requests/pending", params={"skip": 0, "limit": 50})
    antrean_pengajuan = req_pending.json() if req_pending.is_success else []

    audit_params = {"skip": 0, "limit": 30}
    if audit_entity and audit_entity.strip():
        audit_params["entity"] = audit_entity.strip()
    if audit_action and audit_action.strip():
        audit_params["action"] = audit_action.strip()

    audit_res = api(request, "GET", "/audit-logs", params=audit_params)
    audit_items = audit_res.json().get("items", []) if audit_res.is_success else []
    audit_terbatas = audit_res.status_code == 403

    return templates.TemplateResponse(
        request,
        "petugas.html",
        {
            "pending": pending.json(),
            "members": members.json().get("items", []),
            "search": search.strip() if search else "",
            "antrean_pengajuan": antrean_pengajuan,
            "audit_items": audit_items,
            "audit_terbatas": audit_terbatas,
            "audit_entity": audit_entity.strip() if audit_entity else "",
            "audit_action": audit_action.strip() if audit_action else "",
        },
    )


@router.post("/petugas/anggota/{member_id}/{aksi}", response_class=HTMLResponse)
def proses_anggota(request: Request, member_id: int, aksi: Literal["approve", "reject"]):
    return pesan(api(request, "POST", f"/members/{member_id}/{aksi}"))


@router.post("/petugas/anggota/{member_id}/hapus", response_class=HTMLResponse)
def hapus_anggota(request: Request, member_id: int):
    return pesan(
        api(request, "DELETE", f"/members/{member_id}"),
        success_text="Anggota dinonaktifkan (soft delete)",
    )


@router.post("/petugas/transaksi", response_class=HTMLResponse)
def transaksi_loket(
    request: Request,
    jenis: Literal["deposit", "withdraw"] = Form(),
    member_id: int = Form(),
    savings_type: Literal["POKOK", "WAJIB", "SUKARELA"] = Form(),
    amount: str = Form(),
):
    return pesan(
        api(
            request,
            "POST",
            f"/savings/{jenis}",
            json={
                "member_id": member_id,
                "savings_type": savings_type,
                "amount": amount,
            },
        )
    )


@router.post("/petugas/pengajuan/{request_id}/approve", response_class=HTMLResponse)
def setujui_pengajuan(request: Request, request_id: int):
    return pesan(
        api(request, "POST", f"/savings/requests/{request_id}/approve"),
        success_text="Pengajuan disetujui & saldo diperbarui",
    )


@router.post("/petugas/pengajuan/{request_id}/reject", response_class=HTMLResponse)
def tolak_pengajuan(
    request: Request,
    request_id: int,
    reason: str | None = Form(default=None),
):
    payload = {"reason": reason.strip()} if reason and reason.strip() else None
    return pesan(
        api(request, "POST", f"/savings/requests/{request_id}/reject", json=payload),
        success_text="Pengajuan ditolak",
    )


@router.get("/petugas/audit-logs", response_class=HTMLResponse)
def partial_audit_logs(
    request: Request,
    entity: str | None = Query(default=None),
    entity_id: int | None = Query(default=None),
    user_id: int | None = Query(default=None),
    action: str | None = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=100),
):
    params = {"skip": skip, "limit": limit}
    if entity and entity.strip():
        params["entity"] = entity.strip()
    if entity_id is not None:
        params["entity_id"] = entity_id
    if user_id is not None:
        params["user_id"] = user_id
    if action and action.strip():
        params["action"] = action.strip()

    r = api(request, "GET", "/audit-logs", params=params)
    if r.status_code == 401:
        return HTMLResponse("", headers={"HX-Redirect": "/login"})
    if not r.is_success:
        return HTMLResponse(
            f"<p>{escape(extract_detail(r, 'Gagal memuat audit log'))}</p>",
            status_code=r.status_code,
        )

    data = r.json()
    rows = "".join(
        f"<tr>"
        f"<td>{escape(str(item.get('created_at', ''))[:19])}</td>"
        f"<td>{escape(str(item.get('actor_username', '-')))} (#{escape(str(item.get('user_id', '-')))})</td>"
        f"<td>{escape(str(item.get('action', '-')))}</td>"
        f"<td>{escape(str(item.get('entity', '-')))} #{escape(str(item.get('entity_id', '-')))}</td>"
        f"<td>{escape(str(item.get('new_value', '')))}</td>"
        f"</tr>"
        for item in data.get("items", [])
    )
    if not rows:
        rows = '<tr><td colspan="5">Belum ada catatan audit log.</td></tr>'

    return HTMLResponse(
        f"<table><thead><tr><th>Waktu</th><th>Aktor</th><th>Action</th><th>Entity</th><th>Detail Baru</th></tr></thead><tbody>{rows}</tbody></table>"
    )


@router.get("/petugas/anggota/{member_id}/ringkasan", response_class=HTMLResponse)
def ringkasan_anggota_petugas(request: Request, member_id: int):
    rincian_saldo, total_saldo = ambil_rincian_saldo(request, f"/savings/balance/{member_id}")
    if any(rincian_saldo[j] is None for j in rincian_saldo):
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

---

## 4. Kode & Penjelasan Masing-Masing Template (`frontend/templates/`)

### 4.1 `frontend/templates/index.html`

Beranda publik (`/`) hasil adaptasi desain Stitch dengan link FastAPI (`/login`, `/register`, `/privacy_policy`), `current_year` dinamis, informasi legalitas, jenis simpanan, dan struktur kepengurusan tanpa angka statistik dummy.

```html
<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Koperasi Usaha Bersama Mandiri Sejahtera — Portal Resmi</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <link href="https://fonts.googleapis.com/css2?family=Red+Hat+Text:wght@600;700&family=Instrument+Sans:wght@400;600&family=Spline+Sans+Mono:wght@500&family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=block" rel="stylesheet">
  <style>
    body { font-family: "Instrument Sans", sans-serif; background-color: #FAF8FF; color: #1A1B21; }
    h1, h2, h3, .font-headline { font-family: "Red Hat Text", sans-serif; }
    .font-mono { font-family: "Spline Sans Mono", monospace; }
    .material-symbols-outlined { display: inline-block; width: 1em; height: 1em; line-height: 1 !important; overflow: hidden; white-space: nowrap; vertical-align: middle; }
  </style>
</head>
<body class="min-h-screen flex flex-col">
  <header class="sticky top-0 z-30 bg-white border-b border-[#C4C6D4]">
    <div class="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between gap-4">
      <a href="/" class="flex items-center gap-3">
        <span class="material-symbols-outlined text-[#002875] text-3xl" aria-hidden="true">account_balance</span>
        <div>
          <span class="block font-headline font-bold text-base text-[#002875] leading-tight">KOPERASI UB</span>
          <span class="block font-semibold text-xs text-[#106C3D] tracking-wide">MANDIRI SEJAHTERA</span>
        </div>
      </a>

      <nav aria-label="Navigasi Utama" class="hidden md:flex items-center gap-8 text-sm font-semibold text-[#444652]">
        <a href="#tentang-kami" class="hover:text-[#002875]">Tentang &amp; Legalitas</a>
        <a href="#layanan-simpanan" class="hover:text-[#002875]">Simpanan</a>
        <a href="#tata-kelola" class="hover:text-[#002875]">Kepengurusan</a>
        <a href="/privacy_policy" class="hover:text-[#002875]">Kebijakan Privasi</a>
      </nav>

      <div class="flex items-center gap-2">
        <a href="/register" class="px-4 py-2 rounded bg-white text-[#002875] border border-[#C4C6D4] text-sm font-semibold hover:bg-[#F4F3FC]">
          Daftar Anggota
        </a>
        <a href="/login" class="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-[#002875] text-white text-sm font-semibold hover:bg-[#0F3D9E]">
          <span class="material-symbols-outlined text-base" aria-hidden="true">login</span>
          <span>Masuk Portal</span>
        </a>
      </div>
    </div>
  </header>

  <main class="flex-1">
    <section class="bg-[#F4F3FC] border-b border-[#C4C6D4]">
      <div class="max-w-7xl mx-auto px-6 py-12 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
        <div class="lg:col-span-7 flex flex-col gap-5">
          <div class="inline-flex items-center gap-2 self-start px-3 py-1 rounded-full bg-[#9DF2B6] text-[#00391C] text-xs font-semibold">
            <span class="material-symbols-outlined text-sm" aria-hidden="true">verified_user</span>
            <span>Berdiri 18 Agustus 2018 • Kel. Babakan, Bogor</span>
          </div>

          <h1 class="text-3xl md:text-4xl font-bold text-[#1A1B21] leading-tight">
            Koperasi Usaha Bersama Mandiri Sejahtera
          </h1>

          <p class="text-base text-[#444652] max-w-2xl">
            Layanan simpanan anggota dan pengelolaan usaha jamaah yang transparan, tertib pencatatan, dan amanah.
          </p>

          <div class="flex flex-wrap items-center gap-3 pt-1">
            <a href="/login" class="inline-flex items-center gap-2 px-6 py-3 rounded bg-[#002875] text-white text-sm font-semibold hover:bg-[#0F3D9E]">
              <span>Masuk ke Portal</span>
              <span class="material-symbols-outlined text-base" aria-hidden="true">arrow_forward</span>
            </a>
            <a href="#layanan-simpanan" class="px-5 py-3 rounded bg-white text-[#002875] border border-[#C4C6D4] text-sm font-semibold hover:bg-[#EEEDF6]">
              Jenis Simpanan
            </a>
          </div>
        </div>

        <div class="lg:col-span-5">
          <div class="bg-white border border-[#C4C6D4] rounded-lg p-6 flex flex-col gap-4">
            <div class="flex items-center justify-between border-b border-[#C4C6D4] pb-3">
              <div>
                <p class="text-xs font-semibold text-[#444652]">Sistem Informasi Koperasi</p>
                <h2 class="text-lg font-semibold text-[#1A1B21]">Layanan Mandiri &amp; Pengurus</h2>
              </div>
              <span class="px-2.5 py-1 rounded-full bg-[#9DF2B6] text-[#00391C] text-xs font-semibold">Aktif</span>
            </div>
            <ul class="space-y-2.5 text-sm text-[#444652]">
              <li class="flex items-center gap-2">
                <span class="material-symbols-outlined text-[#106C3D] text-base" aria-hidden="true">check_circle</span>
                <span>Cek saldo dan riwayat simpanan pribadi secara real-time</span>
              </li>
              <li class="flex items-center gap-2">
                <span class="material-symbols-outlined text-[#106C3D] text-base" aria-hidden="true">check_circle</span>
                <span>Pengajuan setoran &amp; penarikan mandiri dengan validasi petugas</span>
              </li>
              <li class="flex items-center gap-2">
                <span class="material-symbols-outlined text-[#106C3D] text-base" aria-hidden="true">check_circle</span>
                <span>Hak akses terukur sesuai peran &amp; audit log tercatat</span>
              </li>
            </ul>
          </div>
        </div>
      </div>
    </section>

    <section id="tentang-kami" class="max-w-7xl mx-auto px-6 py-12 border-b border-[#C4C6D4]">
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
        <div class="lg:col-span-7 flex flex-col gap-4">
          <span class="text-xs font-semibold text-[#106C3D]">Tentang Kami</span>
          <h2 class="text-2xl font-bold text-[#1A1B21]">Membangun Kemandirian Ekonomi Jamaah</h2>
          <p class="text-sm md:text-base text-[#444652]">
            Berawal dari semangat memberdayakan pengurus dan jamaah, koperasi hadir menyediakan layanan simpanan terstruktur serta dukungan usaha bersama yang profesional.
          </p>
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
            <div class="bg-white border border-[#C4C6D4] rounded-md p-4 text-sm text-[#1A1B21]">Membentuk usaha yang syariah</div>
            <div class="bg-white border border-[#C4C6D4] rounded-md p-4 text-sm text-[#1A1B21]">Menumbuhkan kemandirian usaha profesional</div>
            <div class="bg-white border border-[#C4C6D4] rounded-md p-4 text-sm text-[#1A1B21]">Mengelola usaha secara berkelanjutan</div>
            <div class="bg-white border border-[#C4C6D4] rounded-md p-4 text-sm text-[#1A1B21]">Mewujudkan kesejahteraan bersama anggota</div>
          </div>
        </div>

        <div class="lg:col-span-5 bg-white border border-[#C4C6D4] rounded-lg p-6">
          <div class="flex items-center justify-between border-b border-[#C4C6D4] pb-3 mb-3">
            <h3 class="text-base font-semibold text-[#106C3D]">Informasi Legalitas</h3>
            <span class="material-symbols-outlined text-[#106C3D]" aria-hidden="true">gavel</span>
          </div>
          <dl class="divide-y divide-[#C4C6D4] text-sm">
            <div class="py-2.5">
              <dt class="text-xs font-semibold text-[#444652]">Badan Hukum</dt>
              <dd class="font-mono text-xs text-[#1A1B21] mt-0.5">009532/BH/M.KUKM.2/IX/2018</dd>
            </div>
            <div class="py-2.5">
              <dt class="text-xs font-semibold text-[#444652]">NIK Koperasi</dt>
              <dd class="font-mono text-xs text-[#1A1B21] mt-0.5">3271040020142</dd>
            </div>
            <div class="py-2.5">
              <dt class="text-xs font-semibold text-[#444652]">NPWP</dt>
              <dd class="font-mono text-xs text-[#1A1B21] mt-0.5">65.026.259.5-404.000</dd>
            </div>
            <div class="py-2.5 flex items-center justify-between">
              <div>
                <dt class="text-xs font-semibold text-[#444652]">Tanggal Berdiri</dt>
                <dd class="font-semibold text-[#1A1B21]">18 Agustus 2018</dd>
              </div>
              <div class="text-right">
                <dt class="text-xs font-semibold text-[#444652]">Lokasi</dt>
                <dd class="font-semibold text-[#1A1B21]">Kel. Babakan, Bogor</dd>
              </div>
            </div>
          </dl>
        </div>
      </div>
    </section>

    <section id="layanan-simpanan" class="bg-[#F4F3FC] border-b border-[#C4C6D4]">
      <div class="max-w-7xl mx-auto px-6 py-12">
        <div class="mb-8 max-w-2xl">
          <h2 class="text-2xl font-bold text-[#1A1B21]">Jenis Simpanan Anggota</h2>
          <p class="text-sm text-[#444652] mt-1">Setiap transaksi dicatat pada buku simpanan yang terpisah agar saldo dan riwayat mudah ditelusuri.</p>
        </div>
        <div class="grid grid-cols-1 md:grid-cols-3 gap-6">
          <article class="bg-white border border-[#C4C6D4] rounded-md p-5 flex flex-col justify-between gap-4">
            <div>
              <h3 class="text-base font-semibold text-[#1A1B21]">Simpanan Pokok</h3>
              <p class="text-sm text-[#444652] mt-1">Setoran awal saat mendaftar sebagai tanda keanggotaan resmi koperasi.</p>
            </div>
            <p class="text-xs font-semibold text-[#002875] pt-3 border-t border-[#C4C6D4]">Sekali saat pendaftaran</p>
          </article>
          <article class="bg-white border border-[#C4C6D4] rounded-md p-5 flex flex-col justify-between gap-4">
            <div>
              <h3 class="text-base font-semibold text-[#1A1B21]">Simpanan Wajib</h3>
              <p class="text-sm text-[#444652] mt-1">Simpanan berkala anggota sesuai ketentuan koperasi.</p>
            </div>
            <p class="text-xs font-semibold text-[#106C3D] pt-3 border-t border-[#C4C6D4]">Berkala • Tidak ditarik selama aktif</p>
          </article>
          <article class="bg-white border border-[#C4C6D4] rounded-md p-5 flex flex-col justify-between gap-4">
            <div>
              <h3 class="text-base font-semibold text-[#1A1B21]">Simpanan Sukarela</h3>
              <p class="text-sm text-[#444652] mt-1">Simpanan fleksibel anggota yang dapat disetor maupun diajukan penarikannya.</p>
            </div>
            <p class="text-xs font-semibold text-[#002875] pt-3 border-t border-[#C4C6D4]">Setor &amp; tarik fleksibel</p>
          </article>
        </div>
      </div>
    </section>

    <section id="tata-kelola" class="max-w-7xl mx-auto px-6 py-12">
      <div class="text-center max-w-xl mx-auto mb-8">
        <span class="text-xs font-semibold text-[#106C3D]">Struktur Organisasi</span>
        <h2 class="text-2xl font-bold text-[#1A1B21] mt-1">Kepengurusan Koperasi</h2>
      </div>
      <div class="max-w-4xl mx-auto grid grid-cols-1 md:grid-cols-3 gap-6 text-sm">
        <div class="bg-white border border-[#C4C6D4] rounded-md p-5">
          <h3 class="font-semibold text-[#106C3D] mb-2">Penasehat</h3>
          <ul class="space-y-1 text-[#1A1B21]">
            <li>H. Ir. Hermanu Widjaja, MSc.</li>
            <li>H. Ir. Agus Effendy</li>
          </ul>
        </div>
        <div class="bg-white border border-[#C4C6D4] rounded-md p-5">
          <h3 class="font-semibold text-[#106C3D] mb-2">Pengawas</h3>
          <ul class="space-y-1 text-[#1A1B21]">
            <li>Riwan Taufid (Ketua)</li>
            <li>H. Ir. Gelar Setya Budi, MSc.</li>
            <li>H. Drs. Asep Ahmad Subagio, MM.</li>
          </ul>
        </div>
        <div class="bg-white border border-[#C4C6D4] rounded-md p-5">
          <h3 class="font-semibold text-[#106C3D] mb-2">Pengurus</h3>
          <ul class="space-y-1 text-[#1A1B21]">
            <li>Ismail Jayaperkasa (Ketua)</li>
            <li>Rizaldi Muflih (Sekretaris)</li>
            <li>Adhi Prayudi Maulana, SE. (Bendahara 1)</li>
            <li>Pradipta Oktarian, S.Ak. (Bendahara 2)</li>
          </ul>
        </div>
      </div>
    </section>
  </main>

  <footer class="bg-[#2F3037] text-[#F1F0F9] border-t border-[#747684]">
    <div class="max-w-7xl mx-auto px-6 py-8 flex flex-col sm:flex-row items-center justify-between gap-4 text-xs">
      <p>&copy; {{ current_year }} Koperasi Usaha Bersama Mandiri Sejahtera.</p>
      <div class="flex items-center gap-6">
        <a href="/login" class="hover:underline">Masuk</a>
        <a href="/register" class="hover:underline">Daftar</a>
        <a href="/privacy_policy" class="hover:underline">Kebijakan Privasi</a>
      </div>
    </div>
  </footer>
</body>
</html>
```

### 4.2 `frontend/templates/privacy_policy.html`

Halaman kebijakan privasi (`/privacy_policy`) sebagai kerangka informasi tata kelola data sistem informasi koperasi.

```html
<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Kebijakan Privasi — Koperasi UB Mandiri Sejahtera</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <link href="https://fonts.googleapis.com/css2?family=Red+Hat+Text:wght@600;700&family=Instrument+Sans:wght@400;600&display=swap" rel="stylesheet">
  <style>
    body { font-family: "Instrument Sans", sans-serif; background-color: #FAF8FF; color: #1A1B21; }
    h1, h2, .font-headline { font-family: "Red Hat Text", sans-serif; }
  </style>
</head>
<body class="min-h-screen flex flex-col">
  <header class="bg-white border-b border-[#C4C6D4]">
    <div class="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between">
      <a href="/" class="font-headline font-bold text-base text-[#002875]">Koperasi UB Mandiri Sejahtera</a>
      <a href="/login" class="text-sm font-semibold text-[#002875] hover:underline">Masuk Portal</a>
    </div>
  </header>

  <main class="flex-1 max-w-4xl w-full mx-auto px-6 py-10">
    <div class="bg-white border border-[#C4C6D4] rounded-lg p-6 md:p-8 flex flex-col gap-6">
      <div>
        <span class="text-xs font-semibold text-[#106C3D]">Tata Kelola Data</span>
        <h1 class="text-2xl font-bold text-[#1A1B21] mt-1">Kebijakan Privasi Sistem Informasi Koperasi</h1>
        <p class="text-xs text-[#444652] mt-1">Draf kerangka untuk ditinjau bersama pengurus koperasi.</p>
      </div>

      <section class="space-y-2 text-sm text-[#444652]">
        <h2 class="text-base font-semibold text-[#1A1B21]">1. Data yang Dikumpulkan</h2>
        <p>Sistem mencatat data pendaftaran keanggotaan (nama lengkap, nomor identitas), kredensial akun, saldo serta riwayat transaksi simpanan, pengajuan transaksi anggota, dan jejak audit operasional.</p>
      </section>

      <section class="space-y-2 text-sm text-[#444652]">
        <h2 class="text-base font-semibold text-[#1A1B21]">2. Tujuan Penggunaan &amp; Hak Akses</h2>
        <p>Data digunakan untuk administrasi keanggotaan, pencatatan simpanan, validasi transaksi, dan akuntabilitas kepengurusan. Akses data dibatasi berdasarkan peran (<span class="font-semibold">RBAC</span>) dan setiap perubahan penting dicatat dalam <span class="font-semibold">audit log</span>.</p>
      </section>

      <section class="space-y-2 text-sm text-[#444652]">
        <h2 class="text-base font-semibold text-[#1A1B21]">3. Penyimpanan &amp; Keamanan</h2>
        <p>Autentikasi menggunakan token akses, password di-hash di sisi server, dan komunikasi antar-layanan dijaga melalui kontrol izin pada endpoint backend.</p>
      </section>

      <div class="pt-4 border-t border-[#C4C6D4] flex items-center justify-between text-sm">
        <a href="/" class="font-semibold text-[#002875] hover:underline">&larr; Kembali ke Beranda</a>
        <span class="text-xs text-[#444652]">&copy; {{ current_year }} Koperasi UB Mandiri Sejahtera</span>
      </div>
    </div>
  </main>
</body>
</html>
```

### 4.3 `frontend/templates/login.html`

Halaman login mandiri (tanpa `base.html`) selaras palet `#002875` / `#106C3D` / `#F4F3FC`, dilengkapi toggle password serta blok pesan `info` dan `error`.

```html
<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Masuk Portal — Koperasi UB Mandiri Sejahtera</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <link href="https://fonts.googleapis.com/css2?family=Red+Hat+Text:wght@600;700&family=Instrument+Sans:wght@400;600&family=Spline+Sans+Mono:wght@500&family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=block" rel="stylesheet">
  <style>
    body { font-family: "Instrument Sans", sans-serif; background-color: #FAF8FF; color: #1A1B21; }
    h1, h2, h3, .font-headline { font-family: "Red Hat Text", sans-serif; }
    .font-mono { font-family: "Spline Sans Mono", monospace; }
    .material-symbols-outlined { display: inline-block; width: 1em; height: 1em; line-height: 1 !important; overflow: hidden; white-space: nowrap; vertical-align: middle; }
  </style>
</head>
<body class="min-h-screen flex flex-col bg-[#F4F3FC] text-[#1A1B21]">
  <header class="bg-white border-b border-[#C4C6D4]">
    <div class="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between gap-4">
      <a href="/" class="inline-flex items-center gap-2 text-sm font-semibold text-[#002875] hover:underline">
        <span class="material-symbols-outlined text-base" aria-hidden="true">arrow_back</span>
        <span>Kembali ke Beranda</span>
      </a>
      <span class="text-xs font-semibold text-[#444652]">Portal Anggota &amp; Pengurus UBMS</span>
    </div>
  </header>

  <main class="flex-1 flex items-center justify-center p-6">
    <div class="w-full max-w-md bg-white border border-[#C4C6D4] rounded-lg p-6 md:p-8 flex flex-col gap-6">
      <div class="flex flex-col items-center gap-2 text-center">
        <div class="w-12 h-12 rounded-full bg-[#F4F3FC] border border-[#C4C6D4] flex items-center justify-center text-[#002875]">
          <span class="material-symbols-outlined text-2xl" aria-hidden="true">account_balance</span>
        </div>
        <div class="leading-tight">
          <span class="block font-headline font-bold text-sm text-[#002875]">KOPERASI UB</span>
          <span class="block text-xs font-semibold text-[#106C3D]">MANDIRI SEJAHTERA</span>
        </div>
        <h1 class="text-xl font-bold text-[#1A1B21] mt-1">Masuk ke Portal UBMS</h1>
        <p class="text-sm text-[#444652]">Masuk menggunakan nomor identitas atau username Anda.</p>
      </div>

      {% if info %}
      <div role="status" class="flex items-start gap-2.5 p-3 rounded bg-[#9DF2B6] text-[#00391C] text-xs font-semibold">
        <span class="material-symbols-outlined text-base shrink-0" aria-hidden="true">check_circle</span>
        <span>{{ info }}</span>
      </div>
      {% endif %}

      {% if error %}
      <div role="alert" class="flex items-start gap-2.5 p-3 rounded bg-[#FFDAD6] text-[#93000A] text-xs font-semibold">
        <span class="material-symbols-outlined text-base shrink-0" aria-hidden="true">error</span>
        <span>{{ error }}</span>
      </div>
      {% endif %}

      <form method="post" action="/login" class="flex flex-col gap-4">
        <label class="flex flex-col gap-1.5 text-xs font-semibold text-[#1A1B21]">
          <span>Nomor Identitas atau Username</span>
          <div class="relative flex items-center">
            <span class="material-symbols-outlined absolute left-3 text-[#444652] text-base pointer-events-none" aria-hidden="true">person</span>
            <input
              type="text"
              name="username"
              autocomplete="username"
              required
              placeholder="Contoh: 3201xxxxxxxx atau admin"
              class="w-full pl-9 pr-3 py-2 bg-white border border-[#C4C6D4] rounded text-sm text-[#1A1B21] placeholder:text-[#747684] focus:border-[#002875] focus:ring-1 focus:ring-[#002875]"
            >
          </div>
        </label>

        <label class="flex flex-col gap-1.5 text-xs font-semibold text-[#1A1B21]">
          <span>Password</span>
          <div class="relative flex items-center">
            <span class="material-symbols-outlined absolute left-3 text-[#444652] text-base pointer-events-none" aria-hidden="true">lock</span>
            <input
              id="login-password"
              type="password"
              name="password"
              autocomplete="current-password"
              required
              placeholder="Masukkan password"
              class="w-full pl-9 pr-10 py-2 bg-white border border-[#C4C6D4] rounded text-sm text-[#1A1B21] placeholder:text-[#747684] focus:border-[#002875] focus:ring-1 focus:ring-[#002875]"
            >
            <button
              type="button"
              onclick="togglePassword('login-password', 'eye-login')"
              aria-label="Tampilkan atau sembunyikan password"
              class="absolute right-2 p-1 text-[#444652] hover:text-[#1A1B21]"
            >
              <span id="eye-login" class="material-symbols-outlined text-base" aria-hidden="true">visibility</span>
            </button>
          </div>
        </label>

        <button
          type="submit"
          class="mt-1 w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded bg-[#002875] text-white text-sm font-semibold hover:bg-[#0F3D9E] transition-colors"
        >
          <span>Masuk ke Portal</span>
          <span class="material-symbols-outlined text-base" aria-hidden="true">login</span>
        </button>
      </form>

      <p class="text-xs text-[#444652] text-center pt-4 border-t border-[#C4C6D4]">
        Belum punya akun?
        <a href="/register" class="font-semibold text-[#002875] hover:underline">Daftar Anggota Baru</a>
      </p>
    </div>
  </main>

  <script>
    function togglePassword(inputId, iconId) {
      const input = document.getElementById(inputId);
      const icon = document.getElementById(iconId);
      if (!input || !icon) return;
      if (input.type === 'password') {
        input.type = 'text';
        icon.textContent = 'visibility_off';
      } else {
        input.type = 'password';
        icon.textContent = 'visibility';
      }
    }
  </script>
</body>
</html>
```

### 4.4 `frontend/templates/register.html`

Halaman pendaftaran anggota baru mandiri (tanpa `base.html`) dengan input `full_name`, `identity_number`, dan `password`.

```html
<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Daftar Anggota — Koperasi UB Mandiri Sejahtera</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <link href="https://fonts.googleapis.com/css2?family=Red+Hat+Text:wght@600;700&family=Instrument+Sans:wght@400;600&family=Spline+Sans+Mono:wght@500&family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=block" rel="stylesheet">
  <style>
    body { font-family: "Instrument Sans", sans-serif; background-color: #FAF8FF; color: #1A1B21; }
    h1, h2, h3, .font-headline { font-family: "Red Hat Text", sans-serif; }
    .font-mono { font-family: "Spline Sans Mono", monospace; }
    .material-symbols-outlined { display: inline-block; width: 1em; height: 1em; line-height: 1 !important; overflow: hidden; white-space: nowrap; vertical-align: middle; }
  </style>
</head>
<body class="min-h-screen flex flex-col bg-[#F4F3FC] text-[#1A1B21]">
  <header class="bg-white border-b border-[#C4C6D4]">
    <div class="max-w-7xl mx-auto px-6 py-4 flex items-center justify-between gap-4">
      <a href="/" class="inline-flex items-center gap-2 text-sm font-semibold text-[#002875] hover:underline">
        <span class="material-symbols-outlined text-base" aria-hidden="true">arrow_back</span>
        <span>Kembali ke Beranda</span>
      </a>
      <span class="text-xs font-semibold text-[#444652]">Portal Anggota &amp; Pengurus UBMS</span>
    </div>
  </header>

  <main class="flex-1 flex items-center justify-center p-6">
    <div class="w-full max-w-md bg-white border border-[#C4C6D4] rounded-lg p-6 md:p-8 flex flex-col gap-6">
      <div class="flex flex-col items-center gap-2 text-center">
        <div class="w-12 h-12 rounded-full bg-[#F4F3FC] border border-[#C4C6D4] flex items-center justify-center text-[#106C3D]">
          <span class="material-symbols-outlined text-2xl" aria-hidden="true">how_to_reg</span>
        </div>
        <div class="leading-tight">
          <span class="block font-headline font-bold text-sm text-[#002875]">KOPERASI UB</span>
          <span class="block text-xs font-semibold text-[#106C3D]">MANDIRI SEJAHTERA</span>
        </div>
        <h1 class="text-xl font-bold text-[#1A1B21] mt-1">Pendaftaran Anggota Baru</h1>
        <p class="text-sm text-[#444652]">Lengkapi data di bawah ini untuk mengajukan keanggotaan.</p>
      </div>

      {% if error %}
      <div role="alert" class="flex items-start gap-2.5 p-3 rounded bg-[#FFDAD6] text-[#93000A] text-xs font-semibold">
        <span class="material-symbols-outlined text-base shrink-0" aria-hidden="true">error</span>
        <span>{{ error }}</span>
      </div>
      {% endif %}

      <form method="post" action="/register" class="flex flex-col gap-4">
        <label class="flex flex-col gap-1.5 text-xs font-semibold text-[#1A1B21]">
          <span>Nama Lengkap</span>
          <div class="relative flex items-center">
            <span class="material-symbols-outlined absolute left-3 text-[#444652] text-base pointer-events-none" aria-hidden="true">badge</span>
            <input
              type="text"
              name="full_name"
              maxlength="100"
              autocomplete="name"
              required
              placeholder="Contoh: Siti Rahmawati"
              class="w-full pl-9 pr-3 py-2 bg-white border border-[#C4C6D4] rounded text-sm text-[#1A1B21] placeholder:text-[#747684] focus:border-[#002875] focus:ring-1 focus:ring-[#002875]"
            >
          </div>
        </label>

        <label class="flex flex-col gap-1.5 text-xs font-semibold text-[#1A1B21]">
          <span>Nomor Identitas (gunakan angka fiktif untuk uji coba)</span>
          <div class="relative flex items-center">
            <span class="material-symbols-outlined absolute left-3 text-[#444652] text-base pointer-events-none" aria-hidden="true">pin</span>
            <input
              type="text"
              name="identity_number"
              maxlength="20"
              inputmode="numeric"
              required
              placeholder="Contoh: 320100000001"
              class="w-full pl-9 pr-3 py-2 bg-white border border-[#C4C6D4] rounded font-mono text-sm text-[#1A1B21] placeholder:text-[#747684] focus:border-[#002875] focus:ring-1 focus:ring-[#002875]"
            >
          </div>
        </label>

        <label class="flex flex-col gap-1.5 text-xs font-semibold text-[#1A1B21]">
          <span>Password</span>
          <div class="relative flex items-center">
            <span class="material-symbols-outlined absolute left-3 text-[#444652] text-base pointer-events-none" aria-hidden="true">lock</span>
            <input
              id="register-password"
              type="password"
              name="password"
              autocomplete="new-password"
              required
              placeholder="Buat password akun"
              class="w-full pl-9 pr-10 py-2 bg-white border border-[#C4C6D4] rounded text-sm text-[#1A1B21] placeholder:text-[#747684] focus:border-[#002875] focus:ring-1 focus:ring-[#002875]"
            >
            <button
              type="button"
              onclick="togglePassword('register-password', 'eye-register')"
              aria-label="Tampilkan atau sembunyikan password"
              class="absolute right-2 p-1 text-[#444652] hover:text-[#1A1B21]"
            >
              <span id="eye-register" class="material-symbols-outlined text-base" aria-hidden="true">visibility</span>
            </button>
          </div>
        </label>

        <div class="bg-[#F4F3FC] border border-[#C4C6D4] rounded p-3 flex items-start gap-2.5 text-xs text-[#444652]">
          <span class="material-symbols-outlined text-[#002875] text-base shrink-0" aria-hidden="true">info</span>
          <p>Pendaftaran akan diverifikasi dan disetujui oleh petugas sebelum akun aktif untuk bertransaksi.</p>
        </div>

        <button
          type="submit"
          class="mt-1 w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded bg-[#106C3D] text-white text-sm font-semibold hover:opacity-95 transition-opacity"
        >
          <span class="material-symbols-outlined text-base" aria-hidden="true">how_to_reg</span>
          <span>Kirim Pendaftaran Anggota</span>
        </button>
      </form>

      <p class="text-xs text-[#444652] text-center pt-4 border-t border-[#C4C6D4]">
        Sudah punya akun?
        <a href="/login" class="font-semibold text-[#002875] hover:underline">Masuk ke Portal</a>
      </p>
    </div>
  </main>

  <script>
    function togglePassword(inputId, iconId) {
      const input = document.getElementById(inputId);
      const icon = document.getElementById(iconId);
      if (!input || !icon) return;
      if (input.type === 'password') {
        input.type = 'text';
        icon.textContent = 'visibility_off';
      } else {
        input.type = 'password';
        icon.textContent = 'visibility';
      }
    }
  </script>
</body>
</html>
```

### 4.5 `frontend/templates/anggota.html` (Versi Terbaru dengan HTMX & Perbaikan `</div>`)

Dashboard anggota (`/anggota`) yang sudah memuat script HTMX di `<head>`, memakai `hx-post="/anggota/pengajuan"` dengan target `#hasil-pengajuan`, memperbarui `#daftar-pengajuan-saya` lewat `/anggota/pengajuan/daftar`, dan memperbaiki penutup `</div>` agar panel **Riwayat Transaksi Tercatat** tampil sejajar sebagai kolom kanan (`lg:col-span-7`).

```html
<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Dashboard Anggota — Koperasi UB Mandiri Sejahtera</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <script src="https://unpkg.com/htmx.org@1.9.12"></script>
  <link href="https://fonts.googleapis.com/css2?family=Red+Hat+Text:wght@600;700&family=Instrument+Sans:wght@400;600&family=Spline+Sans+Mono:wght@500&family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=block" rel="stylesheet">
  <style>
    body { font-family: "Instrument Sans", sans-serif; background-color: #FAF8FF; color: #1A1B21; }
    h1, h2, h3, .font-headline { font-family: "Red Hat Text", sans-serif; }
    .font-mono { font-family: "Spline Sans Mono", monospace; }
    .material-symbols-outlined { display: inline-block; width: 1em; height: 1em; line-height: 1 !important; overflow: hidden; white-space: nowrap; vertical-align: middle; }
  </style>
</head>
<body class="min-h-screen flex bg-[#FAF8FF] text-[#1A1B21]">
  <aside class="w-64 shrink-0 bg-white border-r border-[#C4C6D4] hidden lg:flex flex-col justify-between p-6">
    <div class="flex flex-col gap-6">
      <a href="/" class="flex items-center gap-2.5">
        <span class="material-symbols-outlined text-[#002875] text-2xl" aria-hidden="true">account_balance</span>
        <div>
          <span class="block font-headline font-bold text-sm text-[#002875]">KOPERASI UB</span>
          <span class="block text-xs font-semibold text-[#106C3D]">MANDIRI SEJAHTERA</span>
        </div>
      </a>

      <nav aria-label="Menu Anggota" class="flex flex-col gap-1 text-sm font-semibold">
        <a href="#simpanan" class="flex items-center gap-3 px-3 py-2 rounded bg-[#002875] text-white">
          <span class="material-symbols-outlined text-base" aria-hidden="true">account_balance_wallet</span>
          <span>Simpanan Saya</span>
        </a>
        <a href="#pengajuan" class="flex items-center gap-3 px-3 py-2 rounded text-[#444652] hover:bg-[#F4F3FC]">
          <span class="material-symbols-outlined text-base" aria-hidden="true">swap_horiz</span>
          <span>Ajukan Transaksi</span>
        </a>
        <a href="#riwayat" class="flex items-center gap-3 px-3 py-2 rounded text-[#444652] hover:bg-[#F4F3FC]">
          <span class="material-symbols-outlined text-base" aria-hidden="true">receipt_long</span>
          <span>Pengajuan &amp; Riwayat</span>
        </a>
      </nav>
    </div>

    <div class="border-t border-[#C4C6D4] pt-4 flex flex-col gap-3">
      <div class="bg-[#F4F3FC] rounded p-3">
        <span class="block text-[11px] font-semibold text-[#002875]">PERAN: ANGGOTA</span>
        <p class="font-semibold text-sm text-[#1A1B21] mt-0.5">{{ profil.full_name }}</p>
        <p class="font-mono text-xs text-[#444652]">{{ profil.member_number or "MENUNGGU NO. ANGGOTA" }}</p>
      </div>
      <form method="post" action="/logout">
        <button type="submit" class="w-full flex items-center gap-2 px-3 py-2 rounded text-sm font-semibold text-[#BA1A1A] hover:bg-[#FFDAD6]">
          <span class="material-symbols-outlined text-base" aria-hidden="true">logout</span>
          <span>Keluar</span>
        </button>
      </form>
    </div>
  </aside>

  <div class="flex-1 flex flex-col min-w-0">
    <header class="bg-white border-b border-[#C4C6D4] px-6 md:px-8 py-4 flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="text-xl font-bold text-[#1A1B21]">Dashboard Anggota</h1>
        <p class="text-xs md:text-sm text-[#444652]">Saldo simpanan pribadi, pengajuan setor/tarik mandiri, dan riwayat transaksi.</p>
      </div>
      <span class="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-xs font-semibold {% if profil.status == 'ACTIVE' %}bg-[#9DF2B6] text-[#00391C]{% else %}bg-[#FEF3C7] text-[#78350F]{% endif %}">
        <span class="material-symbols-outlined text-sm" aria-hidden="true">verified</span>
        <span>Status: {{ profil.status }}</span>
      </span>
    </header>

    <main class="flex-1 p-6 md:p-8 max-w-7xl w-full mx-auto flex flex-col gap-8">
      <section id="simpanan" class="flex flex-col gap-4">
        <div class="bg-[#002875] text-white rounded-lg p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <span class="text-xs font-semibold opacity-90">Total Saldo Simpanan Saya</span>
            <p class="text-3xl md:text-4xl font-bold font-mono mt-1">
              {% if total_saldo is not none %}{{ total_saldo | rupiah }}{% else %}Tidak tersedia{% endif %}
            </p>
            <span class="text-xs opacity-85">No. Anggota: {{ profil.member_number or "-" }}</span>
          </div>
          <div class="flex flex-wrap gap-2">
            <button type="button" onclick="pilihJenis('deposit')" class="px-4 py-2 rounded bg-white text-[#002875] text-sm font-semibold hover:bg-[#F4F3FC]">
              Ajukan Setoran
            </button>
            <button type="button" onclick="pilihJenis('withdraw')" class="px-4 py-2 rounded bg-[#0F3D9E] text-white border border-[#C4C6D4]/40 text-sm font-semibold hover:opacity-90">
              Ajukan Penarikan
            </button>
          </div>
        </div>

        <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
          <article class="bg-white border border-[#C4C6D4] rounded-md p-5">
            <span class="text-xs font-semibold text-[#444652]">Simpanan Pokok</span>
            <p class="text-xl font-bold font-mono text-[#1A1B21] mt-2">
              {% if saldo.POKOK is not none %}{{ saldo.POKOK | rupiah }}{% else %}-{% endif %}
            </p>
          </article>
          <article class="bg-white border border-[#C4C6D4] rounded-md p-5">
            <span class="text-xs font-semibold text-[#444652]">Simpanan Wajib</span>
            <p class="text-xl font-bold font-mono text-[#1A1B21] mt-2">
              {% if saldo.WAJIB is not none %}{{ saldo.WAJIB | rupiah }}{% else %}-{% endif %}
            </p>
            <span class="text-xs text-[#444652]">Tidak dapat ditarik selama keanggotaan aktif</span>
          </article>
          <article class="bg-white border border-[#C4C6D4] rounded-md p-5">
            <span class="text-xs font-semibold text-[#444652]">Simpanan Sukarela</span>
            <p class="text-xl font-bold font-mono text-[#1A1B21] mt-2">
              {% if saldo.SUKARELA is not none %}{{ saldo.SUKARELA | rupiah }}{% else %}-{% endif %}
            </p>
          </article>
        </div>
      </section>

      <section id="pengajuan" class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div class="lg:col-span-5 bg-white border border-[#C4C6D4] rounded-md p-5 flex flex-col gap-4">
          <div class="border-b border-[#C4C6D4] pb-3">
            <h2 class="text-base font-bold text-[#1A1B21]">Ajukan Transaksi Mandiri</h2>
            <p class="text-xs text-[#444652] mt-0.5">
              Pengajuan masuk antrean validasi petugas (status <code>PENDING</code>) dan baru masuk saldo setelah disetujui.
            </p>
          </div>

          <form
            hx-post="/anggota/pengajuan"
            hx-target="#hasil-pengajuan"
            hx-swap="innerHTML"
            hx-on::after-request="if(event.detail.successful) { this.reset(); htmx.trigger('#daftar-pengajuan-saya', 'refreshPengajuan'); }"
            class="flex flex-col gap-3"
          >
            <label class="flex flex-col gap-1 text-xs font-semibold text-[#1A1B21]">
              <span>Jenis Transaksi</span>
              <select id="jenis-transaksi" name="jenis" class="rounded border-[#C4C6D4] text-sm">
                <option value="deposit">Setoran (DEPOSIT)</option>
                <option value="withdraw">Penarikan (WITHDRAWAL)</option>
              </select>
            </label>

            <label class="flex flex-col gap-1 text-xs font-semibold text-[#1A1B21]">
              <span>Jenis Simpanan</span>
              <select name="savings_type" class="rounded border-[#C4C6D4] text-sm">
                <option value="SUKARELA">SUKARELA</option>
                <option value="WAJIB">WAJIB</option>
                <option value="POKOK">POKOK</option>
              </select>
            </label>

            <label class="flex flex-col gap-1 text-xs font-semibold text-[#1A1B21]">
              <span>Nominal (Rupiah bulat)</span>
              <input type="number" name="amount" min="1" step="1" required placeholder="Contoh: 50000" class="rounded border-[#C4C6D4] font-mono text-sm">
            </label>

            <button type="submit" class="mt-1 w-full py-2.5 px-4 rounded bg-[#002875] text-white text-sm font-semibold hover:bg-[#0F3D9E]">
              Kirim Pengajuan
            </button>
          </form>

          <div id="hasil-pengajuan" aria-live="polite" class="mt-2"></div>

          <div class="pt-3 border-t border-[#C4C6D4]">
            <div class="flex items-center justify-between mb-2">
              <h3 class="text-xs font-bold uppercase tracking-wide text-[#444652]">Status Pengajuan Saya</h3>
              <button
                type="button"
                hx-get="/anggota/pengajuan/daftar"
                hx-target="#daftar-pengajuan-saya"
                hx-swap="innerHTML"
                class="text-xs font-semibold text-[#002875] hover:underline"
              >
                Muat Ulang
              </button>
            </div>

            <div
              id="daftar-pengajuan-saya"
              hx-get="/anggota/pengajuan/daftar"
              hx-trigger="refreshPengajuan"
              hx-swap="innerHTML"
              class="space-y-2 max-h-64 overflow-y-auto text-xs"
            >
              {% for req in pengajuan %}
              <div class="p-2.5 rounded bg-[#F4F3FC] border border-[#C4C6D4] flex items-center justify-between gap-2">
                <div>
                  <p class="font-semibold text-[#1A1B21]">{{ req.transaction_type }} &bull; {{ req.savings_type }}</p>
                  <p class="font-mono text-[#1A1B21]">{{ req.amount | rupiah }}</p>
                  {% if req.reject_reason %}
                  <p class="text-[#BA1A1A] mt-0.5">Alasan: {{ req.reject_reason }}</p>
                  {% endif %}
                </div>
                <span class="px-2 py-0.5 rounded-full font-semibold
                  {% if req.status == 'APPROVED' %}bg-[#9DF2B6] text-[#00391C]
                  {% elif req.status == 'REJECTED' %}bg-[#FFDAD6] text-[#93000A]
                  {% else %}bg-[#FEF3C7] text-[#78350F]{% endif %}">
                  {{ req.status }}
                </span>
              </div>
              {% else %}
              <p class="text-[#444652]">Belum ada pengajuan transaksi.</p>
              {% endfor %}
            </div>
          </div>
        </div>

        <div id="riwayat" class="lg:col-span-7 bg-white border border-[#C4C6D4] rounded-md overflow-hidden">
          <div class="px-5 py-4 border-b border-[#C4C6D4] flex items-center justify-between">
            <h2 class="text-base font-bold text-[#1A1B21]">Riwayat Transaksi Tercatat</h2>
            <span class="text-xs text-[#444652]">Buku simpanan pribadi</span>
          </div>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-sm">
              <thead class="bg-[#F4F3FC] border-b border-[#C4C6D4] text-xs font-semibold text-[#444652]">
                <tr>
                  <th class="px-4 py-3">Tanggal</th>
                  <th class="px-4 py-3">Jenis</th>
                  <th class="px-4 py-3">Arah</th>
                  <th class="px-4 py-3 text-right">Nominal</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#C4C6D4]">
                {% for item in riwayat %}
                <tr class="hover:bg-[#F4F3FC]">
                  <td class="px-4 py-3 font-mono text-xs text-[#444652]">{{ item.created_at[:10] if item.created_at is string else item.created_at }}</td>
                  <td class="px-4 py-3">{{ item.savings_type }}</td>
                  <td class="px-4 py-3 font-semibold {% if item.transaction_type == 'DEPOSIT' %}text-[#106C3D]{% else %}text-[#1A1B21]{% endif %}">
                    {{ item.transaction_type }}
                  </td>
                  <td class="px-4 py-3 font-mono text-right font-semibold">{{ item.amount | rupiah }}</td>
                </tr>
                {% else %}
                <tr>
                  <td colspan="4" class="px-4 py-6 text-center text-xs text-[#444652]">Belum ada transaksi tercatat.</td>
                </tr>
                {% endfor %}
              </tbody>
            </table>
          </div>
        </div>
      </section>
    </main>
  </div>

  <script>
    function pilihJenis(jenis) {
      const sel = document.getElementById('jenis-transaksi');
      if (sel) {
        sel.value = jenis;
        sel.scrollIntoView({ behavior: 'smooth', block: 'center' });
      }
    }
  </script>
</body>
</html>
```

### 4.6 `frontend/templates/petugas.html` (Versi Utuh dengan HTMX)

Dokumen HTML utuh yang memuat script HTMX di `<head>`, berisi bagian **Pendaftaran Anggota Menunggu**, **Daftar & Cari Anggota**, **Transaksi Loket Langsung**, **Antrean Validasi Pengajuan**, dan **Audit Log Operasional**.

```html
<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Dashboard Petugas — Koperasi UB Mandiri Sejahtera</title>
  <script src="https://cdn.tailwindcss.com?plugins=forms,container-queries"></script>
  <script src="https://unpkg.com/htmx.org@1.9.12"></script>
  <link href="https://fonts.googleapis.com/css2?family=Red+Hat+Text:wght@600;700&family=Instrument+Sans:wght@400;600&family=Spline+Sans+Mono:wght@500&family=Material+Symbols+Outlined:wght,FILL@100..700,0..1&display=block" rel="stylesheet">
  <style>
    body { font-family: "Instrument Sans", sans-serif; background-color: #FAF8FF; color: #1A1B21; }
    h1, h2, h3, .font-headline { font-family: "Red Hat Text", sans-serif; }
    .font-mono { font-family: "Spline Sans Mono", monospace; }
    .material-symbols-outlined { display: inline-block; width: 1em; height: 1em; line-height: 1 !important; overflow: hidden; white-space: nowrap; vertical-align: middle; }
  </style>
</head>
<body class="min-h-screen flex bg-[#FAF8FF] text-[#1A1B21]">
  <aside class="w-64 shrink-0 bg-white border-r border-[#C4C6D4] hidden lg:flex flex-col justify-between p-6">
    <div class="flex flex-col gap-6">
      <a href="/" class="flex items-center gap-2.5">
        <span class="material-symbols-outlined text-[#002875] text-2xl" aria-hidden="true">account_balance</span>
        <div>
          <span class="block font-headline font-bold text-sm text-[#002875]">KOPERASI UB</span>
          <span class="block text-xs font-semibold text-[#106C3D]">MANDIRI SEJAHTERA</span>
        </div>
      </a>

      <nav aria-label="Menu Petugas" class="flex flex-col gap-1 text-sm font-semibold">
        <a href="#pendaftaran" class="flex items-center gap-3 px-3 py-2 rounded text-[#444652] hover:bg-[#F4F3FC]">
          <span class="material-symbols-outlined text-base" aria-hidden="true">how_to_reg</span>
          <span>Pendaftaran Menunggu</span>
        </a>
        <a href="#daftar-anggota" class="flex items-center gap-3 px-3 py-2 rounded bg-[#002875] text-white">
          <span class="material-symbols-outlined text-base" aria-hidden="true">groups</span>
          <span>Daftar &amp; Cari Anggota</span>
        </a>
        <a href="#loket-validasi" class="flex items-center gap-3 px-3 py-2 rounded text-[#444652] hover:bg-[#F4F3FC]">
          <span class="material-symbols-outlined text-base" aria-hidden="true">fact_check</span>
          <span>Loket &amp; Validasi</span>
        </a>
        <a href="#audit-log" class="flex items-center gap-3 px-3 py-2 rounded text-[#444652] hover:bg-[#F4F3FC]">
          <span class="material-symbols-outlined text-base" aria-hidden="true">history</span>
          <span>Audit Log</span>
        </a>
      </nav>
    </div>

    <div class="border-t border-[#C4C6D4] pt-4 flex flex-col gap-3">
      <div class="bg-[#F4F3FC] rounded p-3">
        <span class="block text-[11px] font-semibold text-[#002875]">PERAN: PETUGAS / PENGURUS</span>
        <p class="font-semibold text-sm text-[#1A1B21] mt-0.5">Operasional Koperasi</p>
      </div>
      <form method="post" action="/logout">
        <button type="submit" class="w-full flex items-center gap-2 px-3 py-2 rounded text-sm font-semibold text-[#BA1A1A] hover:bg-[#FFDAD6]">
          <span class="material-symbols-outlined text-base" aria-hidden="true">logout</span>
          <span>Keluar</span>
        </button>
      </form>
    </div>
  </aside>

  <div class="flex-1 flex flex-col min-w-0">
    <header class="bg-white border-b border-[#C4C6D4] px-6 md:px-8 py-4 flex flex-wrap items-center justify-between gap-4">
      <div>
        <h1 class="text-xl font-bold text-[#1A1B21]">Dashboard Petugas</h1>
        <p class="text-xs md:text-sm text-[#444652]">Persetujuan anggota, pencarian &amp; saldo anggota, transaksi loket, validasi pengajuan, dan audit log.</p>
      </div>
    </header>

    <main class="flex-1 p-6 md:p-8 max-w-7xl w-full mx-auto flex flex-col gap-6">
      <!-- Wadah feedback aksi HTMX -->
      <div id="petugas-feedback" class="min-h-6 text-sm font-semibold text-[#002875]"></div>

      <!-- 0. Pendaftaran Anggota Menunggu -->
      <section id="pendaftaran" class="bg-white border border-[#C4C6D4] rounded-md p-5">
        <h2 class="text-lg font-bold text-[#1A1B21] mb-3">Pendaftaran Anggota Menunggu Persetujuan</h2>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-sm">
            <thead class="bg-[#F4F3FC] border-b border-[#C4C6D4] text-xs font-semibold text-[#444652]">
              <tr>
                <th class="px-3 py-2.5">ID</th>
                <th class="px-3 py-2.5">Nama Lengkap</th>
                <th class="px-3 py-2.5">No. Identitas</th>
                <th class="px-3 py-2.5 text-right">Aksi</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[#C4C6D4]">
              {% for p in pending %}
              <tr>
                <td class="px-3 py-2.5 font-mono text-xs">#{{ p.id }}</td>
                <td class="px-3 py-2.5 font-semibold">{{ p.full_name }}</td>
                <td class="px-3 py-2.5 font-mono text-xs">{{ p.identity_number or "-" }}</td>
                <td class="px-3 py-2.5 text-right space-x-2">
                  <button
                    type="button"
                    hx-post="/petugas/anggota/{{ p.id }}/approve"
                    hx-target="#petugas-feedback"
                    class="px-2.5 py-1 rounded bg-[#106C3D] text-white text-xs font-semibold"
                  >
                    Setujui
                  </button>
                  <button
                    type="button"
                    hx-post="/petugas/anggota/{{ p.id }}/reject"
                    hx-target="#petugas-feedback"
                    class="px-2.5 py-1 rounded bg-[#BA1A1A] text-white text-xs font-semibold"
                  >
                    Tolak
                  </button>
                </td>
              </tr>
              {% else %}
              <tr>
                <td colspan="4" class="px-3 py-5 text-center text-xs text-[#444652]">Tidak ada pendaftaran menunggu.</td>
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </section>

      <!-- 1. Pencarian & Daftar Anggota -->
      <section id="daftar-anggota" class="bg-white border border-[#C4C6D4] rounded-md p-5">
        <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2 class="text-lg font-bold text-[#1A1B21]">Daftar Anggota</h2>
          <form method="get" action="/petugas" class="flex items-center gap-2">
            <input
              type="text"
              name="search"
              value="{{ search }}"
              placeholder="Cari nama / no. anggota / identitas..."
              class="rounded border-[#C4C6D4] text-sm px-3 py-1.5"
            >
            <button type="submit" class="px-3.5 py-1.5 rounded bg-[#002875] text-white text-sm font-semibold">
              Cari
            </button>
            {% if search %}
            <a href="/petugas" class="px-3 py-1.5 rounded border border-[#C4C6D4] text-xs font-semibold text-[#444652]">
              Reset
            </a>
            {% endif %}
          </form>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-sm">
            <thead class="bg-[#F4F3FC] border-b border-[#C4C6D4] text-xs font-semibold text-[#444652]">
              <tr>
                <th class="px-3 py-2.5">No. Anggota</th>
                <th class="px-3 py-2.5">Nama Lengkap</th>
                <th class="px-3 py-2.5">Status</th>
                <th class="px-3 py-2.5 text-right">Aksi</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[#C4C6D4]">
              {% for m in members %}
              <tr>
                <td class="px-3 py-2.5 font-mono text-xs">{{ m.member_number or "-" }}</td>
                <td class="px-3 py-2.5 font-semibold">{{ m.full_name }}</td>
                <td class="px-3 py-2.5 text-xs font-semibold">{{ m.status }}</td>
                <td class="px-3 py-2.5 text-right space-x-2">
                  <button
                    type="button"
                    hx-get="/petugas/anggota/{{ m.id }}/ringkasan"
                    hx-target="#detail-anggota-panel"
                    class="px-2.5 py-1 rounded border border-[#002875] text-[#002875] text-xs font-semibold"
                  >
                    Saldo &amp; Riwayat
                  </button>
                  <button
                    type="button"
                    hx-post="/petugas/anggota/{{ m.id }}/hapus"
                    hx-target="#petugas-feedback"
                    hx-confirm="Nonaktifkan anggota ini?"
                    class="px-2.5 py-1 rounded bg-[#FFDAD6] text-[#93000A] text-xs font-semibold"
                  >
                    Nonaktifkan
                  </button>
                </td>
              </tr>
              {% else %}
              <tr>
                <td colspan="4" class="px-3 py-5 text-center text-xs text-[#444652]">Tidak ada data anggota yang cocok.</td>
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
        <div id="detail-anggota-panel" class="mt-4"></div>
      </section>

      <!-- 2. Transaksi Loket & Antrean Validasi Pengajuan Mandiri -->
      <section id="loket-validasi" class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <div class="lg:col-span-4 bg-white border border-[#C4C6D4] rounded-md p-5">
          <h2 class="text-base font-bold text-[#1A1B21] mb-3">Transaksi Loket Langsung</h2>
          <form hx-post="/petugas/transaksi" hx-target="#petugas-feedback" class="flex flex-col gap-3 text-xs">
            <label class="flex flex-col gap-1 font-semibold">
              <span>Jenis Transaksi</span>
              <select name="jenis" class="rounded border-[#C4C6D4] text-sm">
                <option value="deposit">Setoran (DEPOSIT)</option>
                <option value="withdraw">Penarikan (WITHDRAWAL)</option>
              </select>
            </label>
            <label class="flex flex-col gap-1 font-semibold">
              <span>ID Anggota</span>
              <input type="number" name="member_id" min="1" required class="rounded border-[#C4C6D4] font-mono text-sm">
            </label>
            <label class="flex flex-col gap-1 font-semibold">
              <span>Jenis Simpanan</span>
              <select name="savings_type" class="rounded border-[#C4C6D4] text-sm">
                <option value="SUKARELA">SUKARELA</option>
                <option value="WAJIB">WAJIB</option>
                <option value="POKOK">POKOK</option>
              </select>
            </label>
            <label class="flex flex-col gap-1 font-semibold">
              <span>Nominal (Rupiah bulat)</span>
              <input type="number" name="amount" min="1" step="1" required class="rounded border-[#C4C6D4] font-mono text-sm">
            </label>
            <button type="submit" class="mt-1 py-2 px-4 rounded bg-[#002875] text-white text-sm font-semibold">
              Proses Transaksi Loket
            </button>
          </form>
        </div>

        <div class="lg:col-span-8 bg-white border border-[#C4C6D4] rounded-md p-5">
          <h2 class="text-base font-bold text-[#1A1B21] mb-3">Antrean Pengajuan Transaksi (PENDING)</h2>
          <div class="overflow-x-auto">
            <table class="w-full text-left border-collapse text-sm">
              <thead class="bg-[#F4F3FC] border-b border-[#C4C6D4] text-xs font-semibold text-[#444652]">
                <tr>
                  <th class="px-3 py-2.5">ID</th>
                  <th class="px-3 py-2.5">Member ID</th>
                  <th class="px-3 py-2.5">Jenis</th>
                  <th class="px-3 py-2.5">Simpanan</th>
                  <th class="px-3 py-2.5 text-right">Nominal</th>
                  <th class="px-3 py-2.5 text-right">Validasi</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-[#C4C6D4]">
                {% for req in antrean_pengajuan %}
                <tr>
                  <td class="px-3 py-2.5 font-mono text-xs">#{{ req.id }}</td>
                  <td class="px-3 py-2.5 font-mono text-xs">{{ req.member_id }}</td>
                  <td class="px-3 py-2.5 font-semibold">{{ req.transaction_type }}</td>
                  <td class="px-3 py-2.5">{{ req.savings_type }}</td>
                  <td class="px-3 py-2.5 font-mono text-right font-semibold">{{ req.amount | rupiah }}</td>
                  <td class="px-3 py-2.5 text-right">
                    <div class="inline-flex flex-wrap justify-end gap-1.5">
                      <button
                        type="button"
                        hx-post="/petugas/pengajuan/{{ req.id }}/approve"
                        hx-target="#petugas-feedback"
                        class="px-2.5 py-1 rounded bg-[#106C3D] text-white text-xs font-semibold"
                      >
                        Setujui
                      </button>
                      <form hx-post="/petugas/pengajuan/{{ req.id }}/reject" hx-target="#petugas-feedback" class="inline-flex items-center gap-1">
                        <input type="text" name="reason" placeholder="Alasan tolak..." class="rounded border-[#C4C6D4] text-xs px-2 py-1 w-32">
                        <button type="submit" class="px-2.5 py-1 rounded bg-[#BA1A1A] text-white text-xs font-semibold">
                          Tolak
                        </button>
                      </form>
                    </div>
                  </td>
                </tr>
                {% else %}
                <tr>
                  <td colspan="6" class="px-3 py-5 text-center text-xs text-[#444652]">Tidak ada pengajuan menunggu validasi.</td>
                </tr>
                {% endfor %}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- 3. Audit Log -->
      <section id="audit-log" class="bg-white border border-[#C4C6D4] rounded-md p-5">
        <div class="flex flex-wrap items-center justify-between gap-3 mb-3">
          <h2 class="text-lg font-bold text-[#1A1B21]">Audit Log Operasional</h2>
          <form method="get" action="/petugas" class="flex flex-wrap items-center gap-2 text-xs">
            <input type="text" name="audit_entity" value="{{ audit_entity }}" placeholder="Entity (mis. savings_request)" class="rounded border-[#C4C6D4] px-2.5 py-1.5">
            <input type="text" name="audit_action" value="{{ audit_action }}" placeholder="Action (mis. APPROVE_REQUEST)" class="rounded border-[#C4C6D4] px-2.5 py-1.5">
            <button type="submit" class="px-3 py-1.5 rounded bg-[#002875] text-white font-semibold">Filter</button>
          </form>
        </div>

        {% if audit_terbatas %}
        <p class="text-xs text-[#78350F] bg-[#FEF3C7] px-3 py-2 rounded">
          Peran Anda tidak memiliki izin melihat audit log (<code>audit.view</code>).
        </p>
        {% else %}
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-xs">
            <thead class="bg-[#F4F3FC] border-b border-[#C4C6D4] font-semibold text-[#444652]">
              <tr>
                <th class="px-3 py-2">Waktu</th>
                <th class="px-3 py-2">Aktor</th>
                <th class="px-3 py-2">Action</th>
                <th class="px-3 py-2">Entity</th>
                <th class="px-3 py-2">Detail Baru</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-[#C4C6D4]">
              {% for log in audit_items %}
              <tr>
                <td class="px-3 py-2 font-mono text-[#444652]">{{ log.created_at[:19] if log.created_at is string else log.created_at }}</td>
                <td class="px-3 py-2 font-semibold">{{ log.actor_username }} (#{{ log.user_id }})</td>
                <td class="px-3 py-2 font-mono">{{ log.action }}</td>
                <td class="px-3 py-2 font-mono">{{ log.entity }} #{{ log.entity_id }}</td>
                <td class="px-3 py-2 font-mono break-all max-w-md">{{ log.new_value }}</td>
              </tr>
              {% else %}
              <tr>
                <td colspan="5" class="px-3 py-5 text-center text-[#444652]">Belum ada catatan audit log.</td>
              </tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
        {% endif %}
      </section>
    </main>
  </div>
</body>
</html>
```

### 4.7 `frontend/templates/petugas_detail_anggota.html`

Partial HTML yang dimuat ke `#detail-anggota-panel` di dalam `petugas.html` lewat HTMX (`hx-get="/petugas/anggota/{{ m.id }}/ringkasan"`). Sudah dilengkapi gaya Tailwind yang selaras dan pengaman nilai tanggal (`{% if t.created_at %}`).

```html
<article class="bg-[#FAF8FF] border border-[#C4C6D4] rounded-md p-5 flex flex-col gap-5">
  <header class="flex flex-wrap items-center justify-between gap-2 border-b border-[#C4C6D4] pb-3">
    <div class="flex items-center gap-2">
      <span class="material-symbols-outlined text-[#002875] text-lg" aria-hidden="true">account_balance_wallet</span>
      <h3 class="text-base font-bold text-[#1A1B21]">
        Detail Simpanan Anggota <span class="font-mono text-[#002875]">#{{ member_id }}</span>
      </h3>
    </div>
    <span class="px-2.5 py-1 rounded bg-[#002875] text-white font-mono text-xs font-semibold">
      Total: {{ total_saldo | rupiah if total_saldo is not none else "Sebagian saldo tidak bisa dimuat" }}
    </span>
  </header>

  <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
    {% for jenis, jumlah in rincian_saldo.items() %}
    <div class="bg-white border border-[#C4C6D4] rounded p-3.5">
      <span class="block text-xs font-semibold text-[#444652]">{{ jenis }}</span>
      <p class="font-mono text-base font-bold text-[#1A1B21] mt-1">
        {{ jumlah | rupiah if jumlah is not none else "Tidak bisa dimuat" }}
      </p>
    </div>
    {% endfor %}
  </div>

  <div class="flex flex-col gap-2">
    <h4 class="text-sm font-bold text-[#1A1B21]">Riwayat Transaksi</h4>

    {% if riwayat_error %}
    <div role="alert" class="p-3 rounded bg-[#FFDAD6] text-[#93000A] text-xs font-semibold">
      {{ riwayat_error }}
    </div>
    {% elif not riwayat %}
    <p class="text-xs text-[#444652] bg-white border border-[#C4C6D4] rounded p-4 text-center">
      Belum ada transaksi tercatat.
    </p>
    {% else %}
    <div class="overflow-x-auto bg-white border border-[#C4C6D4] rounded">
      <table class="w-full text-left border-collapse text-sm">
        <thead class="bg-[#F4F3FC] border-b border-[#C4C6D4] text-xs font-semibold text-[#444652]">
          <tr>
            <th class="px-3 py-2.5">Tanggal</th>
            <th class="px-3 py-2.5">Jenis Simpanan</th>
            <th class="px-3 py-2.5">Aksi</th>
            <th class="px-3 py-2.5 text-right">Nominal</th>
          </tr>
        </thead>
        <tbody class="divide-y divide-[#C4C6D4]">
          {% for t in riwayat %}
          <tr class="hover:bg-[#F4F3FC]">
            <td class="px-3 py-2.5 font-mono text-xs text-[#444652]">
              {% if t.created_at %}
                {{ t.created_at[:10] if t.created_at is string else t.created_at }}
              {% else %}
                -
              {% endif %}
            </td>
            <td class="px-3 py-2.5">{{ t.savings_type or "-" }}</td>
            <td class="px-3 py-2.5">
              {% if t.transaction_type == "DEPOSIT" %}
              <span class="px-2 py-0.5 rounded-full bg-[#9DF2B6] text-[#00391C] text-xs font-semibold">Setor</span>
              {% elif t.transaction_type == "WITHDRAWAL" %}
              <span class="px-2 py-0.5 rounded-full bg-[#FEF3C7] text-[#78350F] text-xs font-semibold">Tarik</span>
              {% else %}
              <span class="px-2 py-0.5 rounded-full bg-[#EEEDF6] text-[#444652] text-xs font-semibold">{{ t.transaction_type or "-" }}</span>
              {% endif %}
            </td>
            <td class="px-3 py-2.5 font-mono text-right font-semibold">{{ t.amount | rupiah }}</td>
          </tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    {% endif %}
  </div>
</article>
```

---

## 5. Catatan Troubleshooting Lokal & Akses Swagger

1. **`GET / HTTP/1.1 404 Not Found` saat menjalankan `uvicorn app.main:app`:**
   * `app.main:app` hanya berisi endpoint backend (tanpa prefix `/api`), sehingga Swagger backend ada di `/docs` dan tidak melayani `/`.
2. **`RuntimeError: Directory 'D:\UB\frontend\static' does not exist`:**
   * Buat folder `D:\UB\frontend\static` (`mkdir D:\UB\frontend\static`) atau pastikan `os.makedirs(STATIC_DIR, exist_ok=True)` dijalankan sebelum `app.mount("/static", ...)`.
3. **`localhost:8000/api/docs` tidak muncul:**
   * Path `/api/docs` hanya aktif jika aplikasi dijalankan lewat **`server.py`** (ASGI mount `/api` $\rightarrow$ `app.main:app`, `/` $\rightarrow$ `frontend.main:app`):

     ```powershell
     uvicorn server:app --reload --port 8000
     ```
   * Jika `frontend.main:app` dijalankan sendiri, `/docs` yang muncul adalah Swagger frontend (bukan backend).

---

## 6. Database Uji Sementara untuk Testing Tampilan (`run_demo.py`)

Berdasarkan **`Roadmap_Koperasi_Fase4`**, **`Roadmap_Koperasi_Fase2.1`**, dan kondisi proyek saat ini (`server.py`), database uji terpisah (container PostgreSQL sementara tanpa volume di port `55433`) tetap relevan agar data dummy tidak menyentuh database utama/Supabase.

Simpan sebagai **`D:\UB\run_demo.py`** dan jalankan dengan `python run_demo.py` (pastikan Docker Desktop aktif). Tekan **`Ctrl+C`** untuk otomatis mematikan dan menghapus container database demo.

```python
import os
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CONTAINER_NAME = "koperasi-demo-db"
DB_NAME = "koperasi_demo"
DB_USER = "koperasi_demo"
DB_PASSWORD = "demo_only_password"
DB_PORT = "55433"
DATABASE_URL = f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@localhost:{DB_PORT}/{DB_NAME}"
API_URL = "http://127.0.0.1:8000/api"


def run_cmd(cmd, env=None, check=True, capture=False):
    print(f"> {' '.join(cmd)}")
    return subprocess.run(
        cmd,
        cwd=BASE_DIR,
        env=env,
        check=check,
        text=True,
        capture_output=capture,
    )


def wait_for_postgres(timeout=40):
    print("Menunggu PostgreSQL siap menerima koneksi...")
    start = time.time()
    while time.time() - start < timeout:
        res = subprocess.run(
            ["docker", "exec", CONTAINER_NAME, "pg_isready", "-U", DB_USER, "-d", DB_NAME],
            capture_output=True,
            text=True,
        )
        if res.returncode == 0:
            print("PostgreSQL siap!")
            return
        time.sleep(1)
    raise TimeoutError("PostgreSQL tidak siap dalam batas waktu.")


def cleanup():
    print(f"\nMembersihkan container '{CONTAINER_NAME}'...")
    subprocess.run(["docker", "stop", CONTAINER_NAME], capture_output=True)
    subprocess.run(["docker", "rm", CONTAINER_NAME], capture_output=True)
    print("Container database demo telah dihentikan dan dihapus.")


def main():
    (BASE_DIR / "frontend" / "static").mkdir(parents=True, exist_ok=True)
    subprocess.run(["docker", "rm", "-f", CONTAINER_NAME], capture_output=True)

    env = os.environ.copy()
    env["DATABASE_URL"] = DATABASE_URL
    env["API_URL"] = API_URL

    try:
        run_cmd([
            "docker", "run", "-d",
            "--name", CONTAINER_NAME,
            "-e", f"POSTGRES_DB={DB_NAME}",
            "-e", f"POSTGRES_USER={DB_USER}",
            "-e", f"POSTGRES_PASSWORD={DB_PASSWORD}",
            "-p", f"{DB_PORT}:5432",
            "postgres:16-alpine",
        ])

        wait_for_postgres()
        run_cmd([sys.executable, "-m", "alembic", "upgrade", "head"], env=env)

        seed_script = BASE_DIR / "scripts" / "seed_superadmin.py"
        if seed_script.exists():
            run_cmd([sys.executable, str(seed_script)], env=env)
        else:
            print("Peringatan: scripts/seed_superadmin.py tidak ditemukan, dilewati.")

        sql = (
            "INSERT INTO role_permissions (role_id, permission_id) "
            "SELECT r.id, p.id FROM roles r, permissions p "
            "WHERE r.code = 'ANGGOTA' AND p.code = 'savings.view_own' "
            "ON CONFLICT DO NOTHING;"
        )
        run_cmd([
            "docker", "exec", CONTAINER_NAME,
            "psql", "-U", DB_USER, "-d", DB_NAME, "-c", sql,
        ])

        print("\n=== Server Demo Berjalan ===")
        print("Tampilan Web  : http://localhost:8000/")
        print("Swagger API   : http://localhost:8000/api/docs")
        print("Tekan Ctrl+C untuk mematikan server dan menghapus database demo.\n")

        run_cmd([
            sys.executable, "-m", "uvicorn", "server:app",
            "--reload", "--port", "8000",
        ], env=env, check=False)

    except KeyboardInterrupt:
        print("\nDihentikan oleh pengguna.")
    finally:
        cleanup()


if __name__ == "__main__":
    main()
```