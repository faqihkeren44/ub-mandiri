from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.models.enums import RequestStatus, SavingsType, TransactionType

class SavingsOwnRequest(BaseModel):
    """Body untuk transaksi mandiri: TIDAK ada member_id."""
    savings_type: SavingsType
    amount: Decimal = Field(gt=0)

    @field_validator("amount")
    @classmethod
    def amount_must_be_whole_rupiah(cls, value: Decimal) -> Decimal:
        if value != value.to_integral_value():
            raise ValueError("Nominal harus bilangan bulat (Rupiah tidak memiliki pecahan)")
        return value


class SavingsRequest(SavingsOwnRequest):
    """Body transaksi oleh petugas (jalur lama): menambah member_id."""
    member_id: int


class RejectRequestBody(BaseModel):
    reason: str | None = Field(default=None, max_length=255)


class SavingsRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    member_id: int
    savings_type: SavingsType
    transaction_type: TransactionType
    amount: Decimal
    status: RequestStatus
    requested_by_user_id: int
    processed_by_user_id: int | None
    processed_at: datetime | None
    reject_reason: str | None
    created_at: datetime

class BalanceResponse(BaseModel):
    member_id: int
    savings_type: SavingsType
    balance: Decimal

class SavingsHistoryItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    savings_type: SavingsType
    transaction_type: TransactionType
    amount: Decimal
    created_at: datetime