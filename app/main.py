import sqlite3
from fastapi import FastAPI, HTTPException
from app.schemas import ClaimInput
from app.service import evaluate_claim

app = FastAPI(title="Expense Claim Checker", version="1.0.0")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/version")
def version():
    return {"app_version": "1.0.0", "model_version": "rules-v1"}


@app.post("/claims/check")
def check_claim_endpoint(claim: ClaimInput):
    try:
        return evaluate_claim(claim.model_dump(mode="json"))
    except (sqlite3.Error, OSError) as exc:
        raise HTTPException(status_code=503, detail=f"Dataset query failed: {exc}") from exc
