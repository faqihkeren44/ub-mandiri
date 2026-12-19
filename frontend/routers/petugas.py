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
