"""Explainable practice policy. Thresholds are illustrative, not company policy."""
from dataclasses import dataclass, field
from datetime import date
from typing import Any

# Supplied starter thresholds; confirm with the organization before real use.
CATEGORY_LIMITS = {"hotel": 5000.0, "cab": 1500.0}
MEAL_DAILY_CAP = 1200.0
ALLOWED_CATEGORIES = {"meal", "hotel", "cab", "flight", "train", "other"}


@dataclass
class Result:
    decision: str
    explanation: str
    issues: list[str] = field(default_factory=list)
    policy_rules: list[str] = field(default_factory=list)

    @property
    def reason(self) -> str:
        return self.explanation


def _date(value: Any):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def check_claim(claim: dict, duplicate: bool = False, same_day_meals: float = 0.0,
                bill: dict | None = None, bill_error: str | None = None) -> Result:
    issues: list[str] = []
    rules: list[str] = []
    required = ("claim_id", "employee_id", "vendor", "bill_date", "amount", "category", "invoice_number")
    missing = [name for name in required if claim.get(name) in (None, "")]
    if missing:
        issues.extend(f"Missing required field: {name}" for name in missing)
        rules.append("R1 Required claim fields")
    if bill_error:
        issues.append(bill_error)
        rules.append("R2 Bill attachment required and readable")
    if bill is not None:
        for key in ("vendor", "invoice_number", "bill_date", "category", "amount"):
            claimed, extracted = claim.get(key), bill.get(key)
            if extracted in (None, ""):
                issues.append(f"Bill is missing {key}")
            elif claimed not in (None, ""):
                equal = (abs(float(claimed) - float(extracted)) < 0.01 if key == "amount"
                         else str(claimed).strip().casefold() == str(extracted).strip().casefold())
                if not equal:
                    issues.append(f"Bill {key} does not match claim")
        rules.append("R3 Claim must match attached bill")

    if claim.get("travel_start") and claim.get("travel_end"):
        start, end, bill_date = map(_date, (claim["travel_start"], claim["travel_end"], claim.get("bill_date")))
        if not start or not end or start > end:
            issues.append("Travel dates are invalid or travel_start is after travel_end")
            rules.append("R4 Valid travel date range")
        elif bill_date and not start <= bill_date <= end:
            issues.append("Bill date falls outside the travel dates")
            rules.append("R4 Bill date within travel dates")
    if not claim.get("trip_purpose"):
        issues.append("Business purpose is missing")
        rules.append("R5 Business purpose required (starter assumption)")

    try:
        amount = float(claim.get("amount"))
        if amount <= 0:
            raise ValueError
    except (TypeError, ValueError):
        if claim.get("amount") is not None:
            issues.append("Amount must be a positive number")
            rules.append("R1 Positive amount required")
        amount = 0
    category = str(claim.get("category") or "").strip().lower()
    if category and category not in ALLOWED_CATEGORIES:
        issues.append(f"Unrecognized category: {category}")
        rules.append("R6 Supported expense category")
    if duplicate:
        issues.append("Invoice matches an existing claim or historical expense")
        rules.append("R7 Duplicate invoice prohibited")
    if category == "meal" and same_day_meals + amount > MEAL_DAILY_CAP:
        issues.append(f"Daily meal total {same_day_meals + amount:.2f} exceeds cap {MEAL_DAILY_CAP:.2f}")
        rules.append("R8 Daily meal cap (illustrative starter limit)")
    if category in CATEGORY_LIMITS and amount > CATEGORY_LIMITS[category]:
        issues.append(f"{category.title()} amount {amount:.2f} exceeds limit {CATEGORY_LIMITS[category]:.2f}")
        rules.append(f"R9 {category.title()} limit (illustrative starter limit)")

    fatal = any(x.startswith("Invoice matches") or "exceeds cap" in x or "exceeds limit" in x for x in issues)
    if fatal:
        decision = "REJECT"
    elif issues:
        decision = "NEEDS_INFO"
    else:
        decision = "APPROVE"
        rules.append("R10 No configured violation found")
    explanation = "; ".join(issues) if issues else "Required claim and bill checks passed; no configured policy violation was found."
    return Result(decision, explanation, issues, list(dict.fromkeys(rules)) or ["R10 No configured violation found"])
