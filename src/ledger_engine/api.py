from fastapi import FastAPI, HTTPException, Header, Query
from .database import get_connection
from .posting import (
    deposit as post_deposit,
    withdraw as post_withdraw,
    transfer as post_transfer,
)
from .reconciliation import full_reconciliation
from .schemas import (
    CreateAccountRequest,
    AccountResponse,
    BalanceResponse,
    DepositRequest,
    WithdrawalRequest,
    TransferRequest,
    TransactionResponse,
    TransactionDetailResponse,
    ReconciliationResponse,
    ErrorResponse,
)


app = FastAPI(
    title = "Ledger Engine API",
    description = "A double-entry financial ledger engine",
    version = "0.1.0",
)


@app.get("/health")
def health_check():
    return {
        "status" : "healthy",
        "service" : "ledger-engine",
    }

@app.post(
        "/accounts",
        response_model=AccountResponse,
        status_code=201,
        responses={409: {"model": ErrorResponse}},
    )
def create_account(request: CreateAccountRequest):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO accounts (name, currency)
                    VALUES (%s, %s)
                    RETURNING id, name, currency, balance, created_at
                    """,
                    (request.name, request.currency),
                )
                row = cur.fetchone()

    except Exception as exc:
        if "duplicate" in str(exc).lower():
            raise HTTPException(
                status_code=409,
                detail={"error": "conflict", "message": "Account already exists"},
            )
        raise HTTPException(
            status_code=500,
            detail={"error": "internal", "message": "Failed to create account"},
        )

    return AccountResponse(
        id=str(row[0]),
        name=row[1],
        currency=row[2],
        balance=row[3],
        created_at=row[4],
    )
    
    
@app.get(
    "/accounts/{account_id}",
    response_model=AccountResponse,
    responses={404: {"model": ErrorResponse}},
)
def get_account(account_id: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, name, currency, balance, created_at
                FROM accounts
                WHERE id = %s
                """,
                (account_id,),
            )
            row = cur.fetchone()

    if row is None:
        raise HTTPException(
            status_code=404,
            detail={"error": "not_found", "message": "Account not found"},
        )

    return AccountResponse(
        id=str(row[0]),
        name=row[1],
        currency=row[2],
        balance=row[3],
        created_at=row[4],
    )


@app.get(
    "/accounts/{account_id}/balance",
    response_model=BalanceResponse,
    responses={404: {"model": ErrorResponse}},
)
def get_account_balance(account_id: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, currency, balance
                FROM accounts
                WHERE id = %s
                """,
                (account_id,) 
            )
            row = cur.fetchone()
    if row is None:
        raise HTTPException(
            status_code=404,
            detail={"error" : "not_found", "message": "account not found"}
        )
    return BalanceResponse(
        account_id=str(row[0]),
        currency=row[1],
        balance=row[2]
    )


def _raise_for_posting_error(exc: ValueError) -> None:
    """Map domain ValueError from posting.py to appropriate HTTP status codes."""
    msg = str(exc)
    lower = msg.lower()
    if "different request" in lower:
        raise HTTPException(status_code=409, detail={"error": "idempotency_conflict", "message": msg})
    if "do not exist" in lower:
        raise HTTPException(status_code=404, detail={"error": "not_found", "message": msg})
    raise HTTPException(status_code=400, detail={"error": "bad_request", "message": msg})


@app.post(
    "/deposits",
    response_model=TransactionResponse,
    status_code=201,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
def create_deposit(
    request: DepositRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=1, max_length=255),
):
    try:
        tx_id = post_deposit(request.account_id, request.amount, idempotency_key)
    except ValueError as exc:
        _raise_for_posting_error(exc)
    return TransactionResponse(transaction_id=tx_id)


@app.post(
    "/withdrawals",
    response_model=TransactionResponse,
    status_code=201,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
def create_withdrawal(
    request: WithdrawalRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=1, max_length=255),
):
    try:
        tx_id = post_withdraw(request.account_id, request.amount, idempotency_key)
    except ValueError as exc:
        _raise_for_posting_error(exc)
    return TransactionResponse(transaction_id=tx_id)


@app.post(
    "/transfers",
    response_model=TransactionResponse,
    status_code=201,
    responses={400: {"model": ErrorResponse}, 404: {"model": ErrorResponse}, 409: {"model": ErrorResponse}},
)
def create_transfer(
    request: TransferRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=1, max_length=255),
):
    try:
        tx_id = post_transfer(request.source_account_id, request.destination_account_id, request.amount, idempotency_key)
    except ValueError as exc:
        _raise_for_posting_error(exc)
    return TransactionResponse(transaction_id=tx_id)


@app.get(
    "/transactions/{transaction_id}",
    response_model=TransactionDetailResponse,
    responses={404: {"model": ErrorResponse}},
)
def get_transaction(transaction_id: str):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, description, currency, created_at, posted_at
                FROM transactions
                WHERE id = %s
                """,
                (transaction_id,)
            )
            tx_row = cur.fetchone()
            if tx_row is None:
                raise HTTPException(
                    status_code=404,
                    detail={"error" : "not_found", "message" : "Transaction not found"}
                )
            cur.execute(
                """
                SELECT id, account_id, currency, debit, credit, created_at
                FROM ledger_entries
                WHERE transaction_id = %s
                ORDER BY id
                """,
                (transaction_id,)
            )
            entry_rows = cur.fetchall()
    entries = [{
            "id": r[0], 
            "account_id": str(r[1]), 
            "currency": r[2], 
            "debit": r[3], 
            "credit": r[4], 
            "created_at": r[5]
            } for r in entry_rows
        ]
    return TransactionDetailResponse(
        id=str(tx_row[0]),
        description=tx_row[1],
        currency=tx_row[2],
        created_at=tx_row[3], 
        posted_at=tx_row[4], 
        entries=entries
    )


@app.get(
    "/accounts/{account_id}/transactions",
    responses={404: {"model": ErrorResponse}},
)
def get_account_transactions(
    account_id: str,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT 1 
                FROM accounts
                WHERE id = %s
                """,
                (account_id,)
            )
            exists = cur.fetchone()

            if exists is None:
                raise HTTPException(404, detail={"error": "not_found" , "message" : "Account doesn't exists"})
  
            cur.execute(
                """
                SELECT le.id, le.transaction_id, t.description, le.currency, le.debit, le.credit, t.posted_at, le.created_at
                FROM ledger_entries le
                JOIN transactions t 
                ON t.id = le.transaction_id
                WHERE le.account_id = %s
                ORDER BY le.created_at DESC, le.id DESC
                LIMIT %s OFFSET %s
                """,
                (account_id, limit, offset)
            )
            rows = cur.fetchall()

    entries = [
        {
            "id": r[0],
            "transaction_id": str(r[1]),
            "description": r[2],
            "currency": r[3],
            "debit": r[4],
            "credit": r[5],
            "posted_at": r[6],
            "created_at": r[7],
        }
        for r in rows
    ]

    return {
        "account_id": account_id,
        "limit": limit,
        "offset": offset,
        "entries": entries,
    }


@app.get(
    "/reconciliation",
    response_model=ReconciliationResponse,
)
def get_reconciliation():
    report = full_reconciliation()
    return ReconciliationResponse(
        accounts = report["accounts"],
        unbalanced_transactions = report["unbalanced_transactions"],
        transaction_issues = report["transaction_issues"],
        is_healthy = report["is_healthy"]
    )
    