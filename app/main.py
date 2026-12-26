import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from app.core.exceptions import AppError
from app.routers import auth, dkm_groups, members, savings, audit

logger = logging.getLogger(__name__)

app = FastAPI(title="Koperasi Prototype")

app.include_router(auth.router)
app.include_router(members.router)
app.include_router(savings.router)
app.include_router(audit.router)
app.include_router(dkm_groups.router)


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