# Dataset audit

Audit performed read-only on the checked-in JSON, text bills, CSV, and SQLite database. Re-run with `python scripts/dataset_audit.py`. No data files were changed.

## Counts

| Item | Count |
|---|---:|
| Claims in `claims.json` | 100 |
| Bill text files | 100 |
| History CSV records | 50,000 |
| SQLite `claims` rows | 100 |
| SQLite `expense_history` rows | 50,000 |

## Findings

- Missing bill attachments: none.
- Missing claim identifiers, employee IDs, vendors, bill dates, amounts, or categories: none.
- Missing invoice numbers: 3 (CLM-0007, CLM-0029, CLM-0061).
- Missing business purpose: 2 (CLM-0013, CLM-0077).
- Duplicate claim invoice: one repeated vendor/invoice pair, Metro Cabs / INV-00001, on CLM-0001 and CLM-0042.
- Claim amounts are positive numeric values; claim bill dates are valid ISO dates.
- Bill-vs-claim values: all 100 attachments were read and compared; no vendor, invoice, bill date, amount, or category mismatches were found. The three bill invoice values are blank alongside the corresponding blank claim values.
- Vendor/category combinations are not constrained by the starter data contract. Vendor names that sound category-specific appear alongside other categories because the generator chooses vendor and category independently. Treat these as synthetic distribution quirks, not verified policy violations.
- No official ground-truth decision labels are present in the claims JSON, CSV, or SQLite schema. No accuracy metrics can be reported honestly from this dataset.
- The generator comments identify the missing invoice, missing purpose, and duplicate invoice cases as deliberately messy test cases. Other observed properties are not labeled as intentional or accidental by source metadata.

The current SQLite file has 100 claims and 50,000 history rows. The service's case-insensitive `lower(vendor)` predicate cannot seek through the existing exact vendor index. `python scripts/db_performance.py` runs `EXPLAIN QUERY PLAN` and timings on a temporary copy that retains all supplied indexes, then adds the proposed expression index only to that copy. In the latest run, duplicate lookup changed from a full table scan (~10.876 ms per 30-query average) to an indexed search (~0.147 ms). Daily meal aggregation already uses the supplied employee/date index (about 0.159 ms), so no additional history aggregation index is proposed. Timings are environment-dependent and are not a general performance guarantee. Optional duplicate lookup indexes are documented in `scripts/migrations/001_query_indexes.sql`; the file is never applied automatically.
