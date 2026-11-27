from pydantic import BaseModel

class MemberCreate(BaseModel):
    full_name: str
    identity_number: str
    password: str

class MemberOut(BaseModel):
    id: int
    member_number: str | None
    full_name: str
    status: str
    
    class Config:
        from_attributes = True