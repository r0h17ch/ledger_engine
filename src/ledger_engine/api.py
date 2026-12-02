from fastapi import FastAPI, HTTPException
from .database import get_connection
from .schemas import (
    CreateAccountRequest,
    AccountResponse,
    BalanceResponse,
    ErrorResponse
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
    