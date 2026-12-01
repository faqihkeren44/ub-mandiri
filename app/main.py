from fastapi import FastAPI
from app.routers import auth, members, savings, admin

app = FastAPI(title="Koperasi Prototype")
app.include_router(auth.router)
app.include_router(members.router)
app.include_router(savings.router)
app.include_router(admin.router)