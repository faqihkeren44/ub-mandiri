import os
from typing import Literal
import httpx2 as httpx  # paket terpasang bernama httpx2 (lihat requirements.txt); API dipakai lewat alias "httpx"
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from markupsafe import escape

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000/api")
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
