from datetime import date
from pydantic import BaseModel, ConfigDict, Field


class ClaimInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_id: str = Field(min_length=1, max_length=100)
    employee_id: str = Field(min_length=1, max_length=100)
    employee_grade: str = "standard"
    trip_purpose: str | None = None
    travel_start: date | None = None
    travel_end: date | None = None
    vendor: str | None = None
    bill_date: date | None = None
    invoice_number: str | None = None
    amount: float | None = Field(default=None, ge=0)
    category: str | None = None
    bill_text: str | None = None
    bill_text_path: str | None = None
