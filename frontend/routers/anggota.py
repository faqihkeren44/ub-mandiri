from typing import Literal

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from markupsafe import escape

from frontend.config import templates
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
        from frontend.config import format_rupiah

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
