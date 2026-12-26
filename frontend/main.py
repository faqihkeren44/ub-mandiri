from datetime import datetime

import httpx2 as httpx
from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from frontend.config import API_URL, STATIC_DIR, format_rupiah, templates
from frontend.deps import extract_detail
from frontend.routers import anggota as anggota_router
from frontend.routers import petugas as petugas_router

app = FastAPI()
app.state.templates = templates
templates.env.filters["rupiah"] = format_rupiah

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

app.include_router(anggota_router.router)
app.include_router(petugas_router.router)


def ambil_dkm():
    r = httpx.get(f"{API_URL}/dkm-groups", timeout=15.0)
    return r.json() if r.is_success else []

def tampil_register(request: Request, error: str | None = None):
    return templates.TemplateResponse(
        request, "register.html", {"dkm_groups": ambil_dkm(), "error": error})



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
    return tampil_register(request)


@app.post("/register")
def register(
    request: Request,
    full_name: str = Form(), identity_number: str = Form(),
    family_card_number: str = Form(), birth_place: str = Form(),
    birth_date: str = Form(), spouse_name: str = Form(),
    occupation: str = Form(), dkm_group_id: int = Form(),
    address: str = Form(), phone_number: str = Form(),
    password: str = Form(), password_confirm: str = Form(),
    consent: bool = Form(False),
):
    if password != password_confirm:
        return tampil_register(request, "Konfirmasi password tidak cocok")
    payload = {
        "full_name": full_name, "identity_number": identity_number,
        "family_card_number": family_card_number, "birth_place": birth_place,
        "birth_date": birth_date, "spouse_name": spouse_name,
        "occupation": occupation, "dkm_group_id": dkm_group_id,
        "address": address, "phone_number": phone_number,
        "password": password, "consent": consent,
    }
    r = httpx.post(f"{API_URL}/members/register", json=payload, timeout=15.0)
    if not r.is_success:
        return tampil_register(request, extract_detail(r, "Gagal mendaftar"))
    return RedirectResponse("/login?registered=1", status_code=303)