from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from app.core.exceptions import AppError
from app.routers import auth, members, savings

app = FastAPI(title="Koperasi Prototype")

@app.exception_handler(AppError)
def handle_app_error(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={'detail': str(exc.message)})

app.include_router(auth.router)
app.include_router(members.router)
app.include_router(savings.router)