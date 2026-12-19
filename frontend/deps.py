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
