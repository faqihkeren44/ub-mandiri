from pydantic import BaseModel
from app.models.enums import SavingsType

class SavingsRequest(BaseModel):
    member_id: int
    savings_type: SavingsType
    amount: float

class BalanceResponse(BaseModel):
    member_id: int
    savings_type: SavingsType
    balance: float