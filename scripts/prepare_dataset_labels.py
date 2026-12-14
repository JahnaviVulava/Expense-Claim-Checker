"""Create policy-derived benchmark labels and a deterministic group-aware split.

This script only reads the existing JSON, bill text, and SQLite database. It
writes new split/label artifacts; it never writes to the source dataset files.
"""
import csv
import hashlib
import json
import random
import re
import sqlite3
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
CLAIMS_FILE = DATA / "claims" / "claims.json"
DB_FILE = DATA / "expense_claims.db"
SPLIT_FILE = DATA / "splits" / "claim_splits.csv"
DEV_FILE = DATA / "labels" / "development_labels.csv"
TEST_FILE = DATA / "labels" / "sealed_test_labels.csv"
SEED = 20261214
TEST_SIZE = 30
MEAL_CAP = 1200.0
CATEGORY_CAPS = {"hotel": 5000.0, "cab": 1500.0}

FIELD_LABELS = {"vendor": "VENDOR", "bill_date": "DATE", "invoice_number": "INVOICE",
                "amount": "AMOUNT", "category": "CATEGORY"}


def load_claims():
    return json.loads(CLAIMS_FILE.read_text(encoding="utf-8"))


def normalized_key(vendor, invoice):
    return (str(vendor or "").strip().casefold(), str(invoice or "").strip().casefold())


def claim_groups(claims):
    """Group claims sharing a nonblank vendor/invoice key before splitting."""
    by_key = defaultdict(list)
    for claim in claims:
        if claim.get("vendor") and claim.get("invoice_number"):
            by_key[normalized_key(claim["vendor"], claim["invoice_number"])].append(claim["claim_id"])
    groups = [sorted(ids) for ids in by_key.values()]
    groups.extend([[c["claim_id"]] for c in claims
                   if not c.get("vendor") or not c.get("invoice_number")]
                  )
    # Every claim with a key appears in exactly one group, including unique keys.
    included = {claim_id for group in groups for claim_id in group}
    groups.extend([[c["claim_id"]] for c in claims if c["claim_id"] not in included])
    return groups


def build_split(claims):
    groups = claim_groups(claims)
    rng = random.Random(SEED)
    rng.shuffle(groups)
    test_ids = set()
    for group in groups:
        if len(test_ids) == TEST_SIZE:
            break
        # Fit groups into an exact 30-claim holdout; a group that does not fit
        # remains wholly in development, avoiding duplicate leakage.
        if len(test_ids) + len(group) <= TEST_SIZE:
            test_ids.update(group)
    if len(test_ids) != TEST_SIZE:
        raise ValueError("Could not construct the requested exact-size test split.")
    rows = [{"claim_id": c["claim_id"], "split": "sealed_test" if c["claim_id"] in test_ids else "development"}
            for c in claims]
    return sorted(rows, key=lambda row: row["claim_id"])


def read_bill(claim):
    rel = claim.get("bill_text_path")
    if not rel:
        return None, "BILL_MISSING"
    path = (ROOT / rel).resolve()
    if not path.is_relative_to((DATA / "bills").resolve()):
        return None, "BILL_PATH_INVALID"
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return None, "BILL_UNREADABLE"
    values = {}
    for field, label in FIELD_LABELS.items():
        # Horizontal whitespace only: \s would cross line boundaries and
        # accidentally consume the next label when a value is blank.
        match = re.search(rf"(?im)^[ \t]*{label}[ \t]*:[ \t]*([^\r\n]*)[ \t]*$", text)
        if match:
            value = match.group(1).strip()
            if field == "amount" and value:
                try:
                    value = float(value.replace(",", ""))
                except ValueError:
                    value = None
            values[field] = value
    return values, None


def valid_iso(value):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def duplicate_reasons(claims, db):
    by_key = defaultdict(list)
    for c in claims:
        if c.get("vendor") and c.get("invoice_number"):
            by_key[normalized_key(c["vendor"], c["invoice_number"])].append(c)
    reasons = defaultdict(list)
    for (vendor, invoice), records in by_key.items():
        if len(records) > 1:
            ordered = sorted(records, key=lambda c: (str(c.get("bill_date") or ""), c["claim_id"]))
            for c in ordered[1:]:
                reasons[c["claim_id"]].append(
                    f"Duplicate invoice {c.get('vendor')} / {c.get('invoice_number')}; "
                    f"earlier matching claim is {ordered[0]['claim_id']}.")
    for c in claims:
        if not c.get("vendor") or not c.get("invoice_number"):
            continue
        found = db.execute(
            "SELECT history_id FROM expense_history "
            "WHERE lower(trim(vendor))=lower(trim(?)) "
            "AND lower(trim(invoice_number))=lower(trim(?)) LIMIT 1",
            (c["vendor"], c["invoice_number"])).fetchone()
        if found:
            reasons[c["claim_id"]].append(
                f"Invoice matches historical expense history_id {found[0]}.")
    return reasons


def daily_meal_totals(claims, db):
    claim_totals = defaultdict(float)
    history_totals = {}
    claim_ids = defaultdict(list)
    for c in claims:
        if str(c.get("category") or "").strip().casefold() == "meal" and c.get("employee_id") and c.get("bill_date"):
            key = (c["employee_id"], str(c["bill_date"]))
            try:
                amount = float(c.get("amount"))
            except (TypeError, ValueError):
                amount = 0.0
            claim_totals[key] += amount
            claim_ids[key].append(c["claim_id"])
    over_cap = {}
    for key, claim_total in claim_totals.items():
        history_total = float(db.execute(
            "SELECT COALESCE(SUM(amount),0) FROM expense_history "
            "WHERE employee_id=? AND expense_date=? AND lower(category)='meal'", key).fetchone()[0])
        history_totals[key] = history_total
        combined = claim_total + history_total
        if combined > MEAL_CAP:
            over_cap[key] = {"claims_total": claim_total, "history_total": history_total,
                             "combined": combined, "claim_ids": sorted(claim_ids[key])}
    return over_cap


def assign_labels(claims, db):
    duplicates = duplicate_reasons(claims, db)
    meal_over = daily_meal_totals(claims, db)
    labels = []
    for c in claims:
        issues, rules = [], []
        required = ("claim_id", "employee_id", "vendor", "bill_date", "amount", "category", "invoice_number",
                    "trip_purpose", "travel_start", "travel_end")
        for field in required:
            if c.get(field) in (None, ""):
                issues.append(f"Missing required field: {field}")
                rules.append("B1 Required claim information")
        amount = None
        try:
            amount = float(c.get("amount"))
            if amount <= 0:
                raise ValueError
        except (TypeError, ValueError):
            issues.append("Claim amount is not a positive number")
            rules.append("B2 Positive expense amount")

        bill, bill_error = read_bill(c)
        if bill_error:
            issues.append(bill_error.replace("_", " ").title())
            rules.append("B3 Itemized readable receipt required")
        else:
            for field in FIELD_LABELS:
                claimed, extracted = c.get(field), bill.get(field)
                if extracted in (None, ""):
                    issues.append(f"Bill is missing {field}")
                    rules.append("B3 Itemized readable receipt required")
                elif claimed in (None, ""):
                    # Missing claim field is already described above.
                    continue
                else:
                    try:
                        matches = abs(float(claimed) - float(extracted)) < 0.01 if field == "amount" else (
                            str(claimed).strip().casefold() == str(extracted).strip().casefold())
                    except (TypeError, ValueError):
                        matches = False
                    if not matches:
                        issues.append(f"Bill {field} does not match claim")
                        rules.append("B4 Claim must agree with receipt")
        start, end, bill_date = (valid_iso(c.get(k)) for k in ("travel_start", "travel_end", "bill_date"))
        if c.get("travel_start") and not start or c.get("travel_end") and not end or c.get("bill_date") and not bill_date:
            issues.append("Travel or bill date is invalid")
            rules.append("B5 Valid travel and expense dates")
        elif start and end and start > end:
            issues.append("Travel start date is after travel end date")
            rules.append("B5 Valid travel and expense dates")
        elif start and end and bill_date and not start <= bill_date <= end:
            issues.append("Bill date falls outside the travel period")
            rules.append("B5 Expense date within travel period")

        duplicate = duplicates.get(c["claim_id"], [])
        if duplicate:
            issues.extend(duplicate)
            rules.append("B6 One reimbursement per vendor and invoice")
        category = str(c.get("category") or "").strip().casefold()
        if category in CATEGORY_CAPS and amount is not None and amount > CATEGORY_CAPS[category]:
            issues.append(f"{category.title()} claim ₹{amount:.2f} exceeds synthetic cap ₹{CATEGORY_CAPS[category]:.2f}")
            rules.append("B7 Category amount ceiling")
        meal_key = (c.get("employee_id"), str(c.get("bill_date")))
        if category == "meal" and meal_key in meal_over:
            total = meal_over[meal_key]
            issues.append(
                f"Combined daily meal expenditure ₹{total['combined']:.2f} exceeds ₹{MEAL_CAP:.2f} "
                f"(claims ₹{total['claims_total']:.2f} + history ₹{total['history_total']:.2f}); "
                "all affected meal claims for this employee/date are rejected")
            rules.append("B8 Daily meal ceiling")

        fatal = bool(duplicate) or (category in CATEGORY_CAPS and amount is not None and amount > CATEGORY_CAPS[category]) or (category == "meal" and meal_key in meal_over)
        decision = "REJECT" if fatal else ("NEEDS_INFO" if issues else "APPROVE")
        if not rules:
            rules.append("B0 No benchmark violation detected")
        explanation = "; ".join(issues) if issues else "Required claim and receipt checks pass; no synthetic benchmark policy violation was found."
        labels.append({"claim_id": c["claim_id"], "decision": decision,
                       "issue_codes": "|".join(dict.fromkeys(r.split(" ", 1)[0] for r in rules)),
                       "policy_references": "|".join(dict.fromkeys(r.split(" ", 1)[0] for r in rules)),
                       "explanation": explanation})
    return labels, meal_over


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows({key: row.get(key, "") for key in fields} for row in rows)


def main():
    claims = load_claims()
    split_rows = build_split(claims)  # Split is decided without using labels.
    write_csv(SPLIT_FILE, split_rows, ["claim_id", "split"])
    split_by_id = {r["claim_id"]: r["split"] for r in split_rows}
    db = sqlite3.connect(DB_FILE.resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA query_only=ON")
    labels, meal_over = assign_labels(claims, db)
    db.close()
    enriched = [{**r, "split": split_by_id[r["claim_id"]]} for r in labels]
    dev = sorted((r for r in enriched if r["split"] == "development"), key=lambda r:r["claim_id"])
    sealed = sorted((r for r in enriched if r["split"] == "sealed_test"), key=lambda r:r["claim_id"])
    write_csv(DEV_FILE, dev, ["claim_id", "decision", "issue_codes", "policy_references", "explanation"])
    write_csv(TEST_FILE, sealed, ["claim_id", "decision", "issue_codes", "policy_references", "explanation"])
    counts = defaultdict(int)
    for row in enriched:
        counts[(row["split"], row["decision"])] += 1
    print(f"seed={SEED} claims={len(claims)} development={len(dev)} sealed_test={len(sealed)}")
    print("label_counts=" + json.dumps({f"{s}:{d}": n for (s,d),n in sorted(counts.items())}, sort_keys=True))
    print("daily_meal_groups_over_cap=" + str(len(meal_over)))
    for key, info in sorted(meal_over.items()):
        print(f"meal_cap employee={key[0]} date={key[1]} total={info['combined']:.2f} claims={','.join(info['claim_ids'])}")


if __name__ == "__main__":
    main()
