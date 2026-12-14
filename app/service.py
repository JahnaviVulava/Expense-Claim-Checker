import re
from pathlib import Path
from app.config import DATA_DIR
from app.db import connect
from app.policy import check_claim

LABELS = {"vendor": "VENDOR", "bill_date": "DATE", "invoice_number": "INVOICE", "amount": "AMOUNT", "category": "CATEGORY"}


def extract_bill(text: str) -> dict:
    values = {}
    for field, label in LABELS.items():
        # Match horizontal spacing only so an empty value cannot consume the
        # next labeled field on the following line. Keep CRLF files supported.
        match = re.search(rf"(?im)^[ \t]*{label}[ \t]*:[ \t]*([^\r\n]*)\r?$", text)
        if match:
            val = match.group(1).strip()
            if field == "amount":
                try: val = float(val.replace(",", ""))
                except ValueError: continue
            values[field] = val
    return values


def _bill_text(payload: dict) -> tuple[str | None, str | None]:
    if payload.get("bill_text"):
        return payload["bill_text"], None
    rel = payload.get("bill_text_path")
    if not rel:
        return None, "Bill attachment is missing"
    project_root = DATA_DIR.parent.resolve()
    candidate = Path(rel)
    path = (project_root / candidate if candidate.parts and candidate.parts[0].lower() == "data"
            else DATA_DIR / candidate).resolve()
    if not path.is_relative_to(DATA_DIR.resolve()):
        return None, "Bill attachment path is invalid"
    try:
        return path.read_text(encoding="utf-8"), None
    except (OSError, UnicodeError):
        return None, "Bill attachment is missing or unreadable"


def evaluate_claim(payload: dict, db_path=None) -> dict:
    text, error = _bill_text(payload)
    bill = extract_bill(text) if text is not None else None
    with connect() as conn:
        vendor, invoice = payload.get("vendor"), payload.get("invoice_number")
        duplicate = False
        if vendor and invoice:
            duplicate = bool(conn.execute(
                "SELECT 1 FROM expense_history WHERE lower(vendor)=lower(?) AND invoice_number=? LIMIT 1",
                (vendor, invoice)).fetchone())
            if not duplicate:
                duplicate = bool(conn.execute(
                    "SELECT 1 FROM claims WHERE lower(vendor)=lower(?) AND invoice_number=? AND claim_id<>? LIMIT 1",
                    (vendor, invoice, payload.get("claim_id"))).fetchone())
        same_day = 0.0
        if payload.get("employee_id") and payload.get("bill_date"):
            same_day = conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM expense_history WHERE employee_id=? AND expense_date=? AND lower(category)='meal'",
                (payload["employee_id"], str(payload["bill_date"]))
            ).fetchone()[0]
    result = check_claim(payload, duplicate, float(same_day), bill, error)
    return {"claim_id": payload.get("claim_id"), "decision": result.decision,
            "detected_issues": result.issues, "policy_rules": result.policy_rules,
            "explanation": result.explanation}


def evaluate_and_save(payload: dict):
    """Compatibility alias; decisions are deliberately not written to protected DB."""
    return evaluate_claim(payload)
