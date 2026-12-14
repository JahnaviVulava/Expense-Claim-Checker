import sqlite3
import pytest
from app.policy import check_claim
from app.main import app
from fastapi.testclient import TestClient
import app.service as service
from pathlib import Path


def claim(**updates):
    value = {"claim_id":"T-1", "employee_id":"EMP-1", "vendor":"Cafe", "bill_date":"2026-01-01",
             "invoice_number":"INV-1", "amount":300, "category":"meal", "trip_purpose":"Meeting",
             "travel_start":"2026-01-01", "travel_end":"2026-01-02"}
    value.update(updates)
    return value


def test_valid_claim_approved():
    assert check_claim(claim(), bill=claim()).decision == "APPROVE"

def test_amount_above_category_limit():
    assert check_claim(claim(category="cab", amount=1501), bill=claim(category="cab", amount=1501)).decision == "REJECT"

def test_duplicate_invoice_rejected():
    assert check_claim(claim(), duplicate=True).decision == "REJECT"

def test_missing_invoice_needs_info():
    assert check_claim(claim(invoice_number="")).decision == "NEEDS_INFO"

def test_missing_bill_needs_info():
    assert check_claim(claim(), bill_error="Bill attachment is missing").decision == "NEEDS_INFO"

def test_amount_mismatch_needs_info():
    assert check_claim(claim(), bill=claim(amount=301)).decision == "NEEDS_INFO"

def test_vendor_mismatch_needs_info():
    assert check_claim(claim(), bill=claim(vendor="Other Cafe")).decision == "NEEDS_INFO"

def test_daily_meal_cap_violation():
    assert check_claim(claim(), same_day_meals=1000, bill=claim()).decision == "REJECT"

def test_multiple_issues_reported():
    result = check_claim(claim(invoice_number="", vendor="Wrong"), bill=claim(vendor="Cafe", invoice_number="INV-1"), duplicate=True)
    assert result.decision == "REJECT" and len(result.issues) >= 2 and result.policy_rules

def test_invalid_claim_input_returns_422():
    response = TestClient(app).post("/claims/check", json={"claim_id":""})
    assert response.status_code == 422

def test_endpoint_uses_database_without_writing(monkeypatch):
    testdb = sqlite3.connect(":memory:")
    testdb.row_factory = sqlite3.Row
    testdb.executescript("CREATE TABLE expense_history(employee_id,expense_date,vendor,invoice_number,amount,category); CREATE TABLE claims(claim_id,vendor,invoice_number);")
    monkeypatch.setattr(service, "connect", lambda: testdb)
    monkeypatch.setattr(service, "_bill_text", lambda payload: ("VENDOR: Cafe\nDATE: 2026-01-01\nINVOICE: INV-1\nAMOUNT: 300\nCATEGORY: meal\n", None))
    result = service.evaluate_claim(claim())
    assert result["decision"] == "APPROVE"
    assert testdb.execute("SELECT count(*) FROM claims").fetchone()[0] == 0

def test_existing_project_relative_bill_path_loads():
    root = Path(service.DATA_DIR).parent
    text, error = service._bill_text({"bill_text_path": "data/bills/CLM-0001.txt"})
    assert error is None and text and text.startswith("VENDOR:")
