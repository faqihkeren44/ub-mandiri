# app/schemas/member.py
from datetime import date
from pydantic import BaseModel, ConfigDict, Field, field_validator

class MemberCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    full_name: str = Field(min_length=3, max_length=100)
    identity_number: str = Field(pattern=r"^[0-9]{16}$")
    family_card_number: str = Field(pattern=r"^[0-9]{16}$")
    birth_place: str = Field(min_length=2, max_length=100)
    birth_date: date
    spouse_name: str = Field(min_length=1, max_length=100)  # "-" jika belum menikah
    occupation: str = Field(min_length=2, max_length=100)
    dkm_group_id: int
    address: str = Field(min_length=5, max_length=500)
    phone_number: str = Field(pattern=r"^08[0-9]{8,12}$")
    password: str = Field(min_length=8, max_length=72)
    consent: bool

    @field_validator("birth_date")
    @classmethod
    def birth_date_in_past(cls, value: date) -> date:
        if value >= date.today():
            raise ValueError("Tanggal lahir tidak valid")
        return value

    @field_validator("password")
    @classmethod
    def password_has_letter_and_digit(cls, value: str) -> str:
        if not (any(c.isalpha() for c in value) and any(c.isdigit() for c in value)):
            raise ValueError("Password harus berisi huruf dan angka")
        return value

    @field_validator("consent")
    @classmethod
    def consent_required(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Persetujuan kebijakan privasi dan ketentuan wajib dicentang")
        return value

class MemberOut(BaseModel):
    """Untuk daftar. Sengaja tanpa NIK, KK, dan alamat."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    member_number: str | None
    registration_code: str | None
    full_name: str
    status: str


class MemberDetailOut(MemberOut):
    """Hanya untuk pemilik data (/members/me)."""
    identity_number: str
    family_card_number: str | None
    birth_place: str | None
    birth_date: date | None
    spouse_name: str | None
    occupation: str | None
    dkm_group_name: str | None
    address: str | None
    phone_number: str | None


class DkmGroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str