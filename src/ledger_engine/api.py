from fastapi import FastAPI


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