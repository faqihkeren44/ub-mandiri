from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.models.enums import SavingsType, TransactionType

class SavingsRequest(BaseModel):
    member_id: int
    savings_type: SavingsType
    amount: Decimal = Field(gt=0)

    @field_validator("amount")
    @classmethod
    def amount_must_be_whole_rupiah(cls, value: Decimal) -> Decimal:
        if value != value.to_integral_value():
            raise ValueError("Nominal harus bilangan bulat (Rupiah tidak memiliki pecahan)")
        return value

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