"""Read-only audit of the checked-in data files and SQLite database."""
import csv, json, sqlite3
from collections import Counter
from datetime import date
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

def audit():
    claims = json.loads((DATA / "claims/claims.json").read_text(encoding="utf-8"))
    bills = list((DATA / "bills").glob("*.txt"))
    with (DATA / "history/history_50000.csv").open(encoding="utf-8", newline="") as f:
        history = list(csv.DictReader(f))
    missing_bills = [c["claim_id"] for c in claims if not (ROOT / c.get("bill_text_path", "")).is_file()]
    missing = {k: [c["claim_id"] for c in claims if c.get(k) in (None, "")] for k in
               ("claim_id", "employee_id", "vendor", "bill_date", "invoice_number", "amount", "category", "trip_purpose")}
    dup_claim = [(v, i, n) for (v, i), n in Counter((str(c.get("vendor", "")).casefold(), c.get("invoice_number")) for c in claims if c.get("invoice_number")).items() if n > 1]
    with sqlite3.connect(f"file:{(DATA/'expense_claims.db').as_posix()}?mode=ro", uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        dup_history = db.execute("SELECT vendor, invoice_number, COUNT(*) FROM expense_history WHERE invoice_number IS NOT NULL AND invoice_number<>'' GROUP BY vendor, invoice_number HAVING COUNT(*)>1").fetchall()
        db_counts = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("claims", "expense_history")}
    invalid_amounts = [c["claim_id"] for c in claims if not isinstance(c.get("amount"), (int, float)) or c["amount"] <= 0]
    invalid_dates = []
    for c in claims:
        try: date.fromisoformat(c.get("bill_date", ""))
        except ValueError: invalid_dates.append(c["claim_id"])
    return locals()

if __name__ == "__main__":
    a = audit()
    print(f"claims={len(a['claims'])} bills={len(a['bills'])} history_csv={len(a['history'])} database={a['db_counts']}")
    print(f"missing bill files={a['missing_bills']} missing fields={ {k:v for k,v in a['missing'].items() if v} }")
    print(f"duplicate claims={a['dup_claim']} duplicate history groups={len(a['dup_history'])}")
    print(f"invalid amounts={a['invalid_amounts']} invalid dates={a['invalid_dates']}")
