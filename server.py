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