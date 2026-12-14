"""Validate source data and preparation artifacts without reading test labels."""
import csv
import hashlib
import json
import sqlite3
from collections import Counter
from pathlib import Path

from prepare_dataset_labels import DATA, DB_FILE, ROOT, read_bill

EXPECTED_HASHES = {
    "data/claims/claims.json": "da0472ce70ced563c623b6d3edacdaf259cc0b2a9c230328a5c4edbc0da07e3a",
    "data/history/history_50000.csv": "b01856970f9f5f492643a08bddbca9c363dd0f1bac4751dedd9b945ef38dd3ab",
    "data/expense_claims.db": "d52eaca106f4d7f7b479c8fdc7dee4b2e2c8c51e751d017272c3b98588046d08",
}


def rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main():
    claims = json.loads((DATA / "claims/claims.json").read_text(encoding="utf-8"))
    claim_by_id = {c["claim_id"]: c for c in claims}
    split_rows = rows(DATA / "splits/claim_splits.csv")
    split = {r["claim_id"]: r["split"] for r in split_rows}
    dev = rows(DATA / "labels/development_labels.csv")
    # Read test IDs and record count only; never load decision or explanation values.
    test_ids = []
    with (DATA / "labels/sealed_test_labels.csv").open(encoding="utf-8") as f:
        next(f)  # Header
        for line in f:
            # Claim IDs contain no CSV quoting; take only the first field.
            test_ids.append(line.split(",", 1)[0])

    missing_bills, mismatches = [], []
    for c in claims:
        bill, err = read_bill(c)
        if err:
            missing_bills.append(c["claim_id"])
            continue
        for field in ("vendor", "invoice_number", "bill_date", "amount", "category"):
            source, attached = c.get(field), bill.get(field)
            if field == "amount":
                same = attached not in (None, "") and abs(float(source) - float(attached)) < 0.01
            else:
                same = str(source or "").strip().casefold() == str(attached or "").strip().casefold()
            if not same:
                mismatches.append((c["claim_id"], field))

    with sqlite3.connect(DB_FILE.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.execute("PRAGMA query_only=ON")
        history_count = db.execute("SELECT COUNT(*) FROM expense_history").fetchone()[0]
        claim_table_count = db.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
        duplicate_history_count = db.execute(
            "SELECT COUNT(*) FROM (SELECT 1 FROM expense_history WHERE invoice_number IS NOT NULL "
            "AND trim(invoice_number)<>'' GROUP BY lower(trim(vendor)),lower(trim(invoice_number)) HAVING COUNT(*)>1)"
        ).fetchone()[0]

    source_hashes = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in EXPECTED_HASHES}
    pair_same_split = split.get("CLM-0001") == split.get("CLM-0042")
    expected_dev = {claim_id for claim_id, name in split.items() if name == "development"}
    expected_test = {claim_id for claim_id, name in split.items() if name == "sealed_test"}
    dev_counts = Counter(r["decision"] for r in dev)
    checks = {
        "100_claims": len(claims) == 100,
        "100_bill_files": len(list((DATA / "bills").glob("*.txt"))) == 100,
        "50000_history_rows_csv": sum(1 for _ in (DATA / "history/history_50000.csv").open(encoding="utf-8")) - 1 == 50000,
        "database_row_counts": claim_table_count == 100 and history_count == 50000,
        "no_missing_bills": not missing_bills,
        "no_claim_bill_mismatches": not mismatches,
        "split_has_100_unique_claims": len(split_rows) == 100 and len(split) == 100 and set(split) == set(claim_by_id),
        "split_is_70_30": len(expected_dev) == 70 and len(expected_test) == 30,
        "duplicate_pair_stays_together": pair_same_split,
        "development_labels_cover_development": len(dev) == 70 and {r["claim_id"] for r in dev} == expected_dev,
        "development_labels_complete": all(r["decision"] in {"APPROVE", "REJECT", "NEEDS_INFO"} and r["policy_references"] and r["explanation"] for r in dev),
        "sealed_labels_count_and_ids_only": len(test_ids) == 30 and set(test_ids) == expected_test,
        "source_hashes_unchanged": source_hashes == EXPECTED_HASHES,
        "no_duplicate_history_invoice_groups": duplicate_history_count == 0,
    }
    print("Source missing bill attachments:", missing_bills)
    print("Source claim/bill mismatches:", mismatches)
    print("Development label distribution:", dict(dev_counts))
    print("Source hashes unchanged:", source_hashes == EXPECTED_HASHES)
    print("Checks:", json.dumps(checks, sort_keys=True))
    if not all(checks.values()):
        raise SystemExit("Dataset validation failed.")
    print("All dataset artifact checks passed. Sealed decisions/explanations were not read.")


if __name__ == "__main__":
    main()
