import logging
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.exc import IntegrityError
from app.core.exceptions import AppError
from app.routers import auth, members, savings

app = FastAPI(title="Koperasi Prototype")
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))
logger = logging.getLogger(__name__)

@app.get("/ui", response_class=HTMLResponse)
def koperasi_ui(request: Request):
    return templates.TemplateResponse(request, "koperasi.html", {})

@app.exception_handler(AppError)
def handle_app_error(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})

@app.exception_handler(IntegrityError)
def handle_integrity_error(request: Request, exc: IntegrityError):
    db_detail = str(getattr(exc, "orig", exc))
    logger.warning("Database integrity error pada %s: %s", request.url.path, db_detail)
    return JSONResponse(
        status_code=409,
        content={"detail": "Data konflik atau sudah terdaftar di sistem."},
    )

@app.exception_handler(Exception)
def handle_unhandled_exception(request: Request, exc: Exception):
    logger.error("Unhandled error pada %s: %s", request.url.path, exc, exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Terjadi kesalahan internal pada server."},
    )

app.include_router(auth.router)
app.include_router(members.router)
app.include_router(savings.router)