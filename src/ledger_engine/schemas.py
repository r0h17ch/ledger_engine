"""
Pydantic models for the ledger engine api.
all fin amount will be in int minor unit, no float values will be used
"""
from pydantic import BaseModel, Field
from datetime import datetime


# account models

class CreateAccountRequest(BaseModel):
    "Request body for new account creation"
    name : str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Human-readable account name",
        examples=["Rohit Chauhan", "Arnav Lassi"]
    )
    currency: str = Field(
        default="INR",
        pattern=r"^[A-Z]{3}$",
        description="ISO 4217 currency code",
        examples=["INR","USD"]
    )

class AccountResponse(BaseModel):
    """Response body representing an account"""
    id: str
    name: str
    currency: str
    balance: int = Field(
        description="Balance in minor currency units (ex: paise, cents)"
    )
    created_at: datetime

class BalanceResponse(BaseModel):
    "response body for a balance lookup"
    account_id: str
    currency: str
    balance: int = Field(
        description="balance in minor currency units"
    )


# transaction models

class DepositRequest(BaseModel):
    "Request body for a deposit"
    account_id: str = Field(
        ...,
        min_length=1,
        description="target account UUID",
    )
    amount: int = Field(
        ...,
        gt=0,
        description="amount in minor currency units (must be +ve int)",
        examples=[10000],
    )

class WithdrawalRequest(BaseModel):
    """request body for a withdrawal"""
    account_id: str = Field(
        ...,
        min_length=1,
        description="source account UUID",
    )
    amount: int = Field(
        ...,
        gt = 0,
        description= "amount in minor currency units (must be +ve int)",
        examples=[50000],
    )

class TransferRequest(BaseModel):
    """Request body for a transfer between two accounts."""
    source_account_id: str = Field(
        ...,
        min_length=1,
        description="Account to debit",
    )
    destination_account_id: str = Field(
        ...,
        min_length=1,
        description="Account to credit",
    )
    amount: int = Field(
        ...,
        gt=0,
        description="Amount in minor currency units (must be positive integer)",
        examples=[40000],
    )

class TransactionResponse(BaseModel):
    """Response body after a successful financial operation."""
    transaction_id: str
    status: str = "posted"
    
    
class TransactionDetailResponse(BaseModel):
    """Detailed transaction with its ledger entries."""
    id: str
    description: str | None
    currency: str
    created_at: datetime
    posted_at: datetime | None
    entries: list[dict]

# reconciliation models

class ReconciliationResponse(BaseModel):
    """Full reconciliation report."""
    accounts: dict
    unbalanced_transactions: int
    transaction_issues: list[dict]
    is_healthy: bool

# error model

class ErrorResponse(BaseModel):
    """Standard error response body."""
    error: str = Field(description="Error type/code")
    message: str = Field(description="Human-readable error message")