from pydantic import BaseModel, ConfigDict

class MemberCreate(BaseModel):
    full_name: str
    identity_number: str
    password: str

class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    member_number: str | None
    full_name: str
    status: str

class MemberListResponse(BaseModel):
    items: list[MemberOut]
    total: int
    skip: int
    limit: int