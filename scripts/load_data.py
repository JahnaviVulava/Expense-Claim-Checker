import csv, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.db import init_db, connect

def main():
    init_db()
    claims = json.loads((ROOT / "data/claims/claims.json").read_text(encoding="utf-8"))
    with connect() as conn:
        for c in claims:
            conn.execute(
                """INSERT OR REPLACE INTO claims
                (claim_id, employee_id, employee_grade, trip_purpose, travel_start,
                 travel_end, vendor, bill_date, invoice_number, amount, category, bill_text_path)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (c["claim_id"], c["employee_id"], c["employee_grade"], c["trip_purpose"],
                 c["travel_start"], c["travel_end"], c["vendor"], c["bill_date"],
                 c["invoice_number"], c["amount"], c["category"], c["bill_text_path"])
            )
        with (ROOT / "data/history/history_50000.csv").open(encoding="utf-8") as f:
            reader = csv.DictReader(f)
            conn.executemany(
                """INSERT OR REPLACE INTO expense_history
                (history_id, employee_id, expense_date, vendor, invoice_number, amount, category)
                VALUES (:history_id, :employee_id, :expense_date, :vendor, :invoice_number, :amount, :category)""",
                reader
            )
    print("Loaded claims and history into SQLite.")

if __name__ == "__main__":
    main()
