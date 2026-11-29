from fastapi import FastAPI
from app.routers import auth, members, savings

app = FastAPI(title="Koperasi Prototype")
app.include_router(members.router)
