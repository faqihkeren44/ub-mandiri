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
