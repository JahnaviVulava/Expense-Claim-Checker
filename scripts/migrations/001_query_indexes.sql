-- Optional query indexes for a disposable or explicitly managed copy.
-- Never apply automatically to the protected supplied database.
CREATE INDEX IF NOT EXISTS idx_history_vendor_invoice_lower
    ON expense_history(lower(vendor), invoice_number)
    WHERE invoice_number IS NOT NULL AND invoice_number <> '';
CREATE INDEX IF NOT EXISTS idx_claims_vendor_invoice_lower
    ON claims(lower(vendor), invoice_number)
    WHERE invoice_number IS NOT NULL AND invoice_number <> '';
