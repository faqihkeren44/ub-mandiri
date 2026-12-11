from decimal import Decimal
from pydantic import BaseModel, Field
from app.models.enums import SavingsType

class SavingsRequest(BaseModel):
    member_id: int
    savings_type: SavingsType
    amount: Decimal = Field(gt=0)

class BalanceResponse(BaseModel):
    member_id: int
    savings_type: SavingsType
    balance: Decimal