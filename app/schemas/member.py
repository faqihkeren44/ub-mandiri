from pydantic import BaseModel, ConfigDict, Field

class MemberCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=100)
    identity_number: str = Field(min_length=1, max_length=20)
    password: str = Field(min_length=8, max_length=72)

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