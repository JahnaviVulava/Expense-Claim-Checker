import csv, json, random
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BILLS = DATA / "bills"
BILLS.mkdir(parents=True, exist_ok=True)
rng = random.Random(2026)

vendors = ["Metro Cabs", "City Hotel", "Green Cafe", "Skyline Travel", "Rail Connect"]
categories = ["meal", "hotel", "cab", "flight", "train"]
claims = []

start = date(2026, 1, 1)
for i in range(1, 101):
    category = rng.choice(categories)
    amount_ranges = {"meal": (150, 1800), "hotel": (1800, 7500), "cab": (200, 2200),
                     "flight": (2500, 12000), "train": (300, 2500)}
    amount = round(rng.uniform(*amount_ranges[category]), 2)
    bill_date = start + timedelta(days=rng.randrange(90))
    vendor = rng.choice(vendors)
    invoice = f"INV-{i:05d}"
    # Add deliberate messy cases: missing invoice, missing purpose and duplicate invoice.
    if i in (7, 29, 61):
        invoice = ""
    if i == 42:
        invoice = "INV-00001"  # duplicate of first claim's invoice (vendor may differ)
        vendor = claims[0]["vendor"]
    purpose = None if i in (13, 77) else "Business meeting"
    claim = {
        "claim_id": f"CLM-{i:04d}", "employee_id": f"EMP-{rng.randrange(1, 26):03d}",
        "employee_grade": rng.choice(["standard", "senior"]), "trip_purpose": purpose,
        "travel_start": str(bill_date), "travel_end": str(bill_date + timedelta(days=2)),
        "vendor": vendor, "bill_date": str(bill_date), "invoice_number": invoice,
        "amount": amount, "category": category
    }
    claims.append(claim)
    bill_path = BILLS / f"{claim['claim_id']}.txt"
    bill_path.write_text(
        f"VENDOR: {vendor}\nDATE: {bill_date}\nINVOICE: {invoice}\n"
        f"AMOUNT: {amount:.2f}\nCATEGORY: {category}\n",
        encoding="utf-8"
    )
    claim["bill_text_path"] = str(bill_path.relative_to(ROOT))

(DATA / "claims").mkdir(exist_ok=True)
with (DATA / "claims" / "claims.json").open("w", encoding="utf-8") as f:
    json.dump(claims, f, indent=2)

(DATA / "history").mkdir(exist_ok=True)
with (DATA / "history" / "history_50000.csv").open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["history_id", "employee_id", "expense_date", "vendor", "invoice_number", "amount", "category"])
    for i in range(1, 50001):
        d = start + timedelta(days=rng.randrange(365))
        cat = rng.choice(categories)
        lo, hi = amount_ranges[cat]
        writer.writerow([i, f"EMP-{rng.randrange(1, 501):03d}", d, rng.choice(vendors),
                         f"HIST-{i:07d}", round(rng.uniform(lo, hi), 2), cat])

print("Generated 100 claims, bill text files, and 50,000 history rows.")
