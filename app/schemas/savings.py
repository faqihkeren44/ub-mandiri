from pydantic import BaseModel

class SavingsRequest(BaseModel):
    member_id: int
    savings_type: str   # POKOK / WAJIB / SUKARELA
    amount: float

class BalanceResponse(BaseModel):
    member_id: int
    savings_type: str
    balance: float