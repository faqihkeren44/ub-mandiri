from pydantic import BaseModel

class LoginRequest(BaseModel):
    identity_number: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class AdminLoginRequest(BaseModel):
    username: str
    password: str