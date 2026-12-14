# Dataset preparation validation report

**Benchmark policy:** `docs/reimbursement_policy.md`, version 1.0  
**Split seed:** `20261214`  
**Validation scope:** read-only checks of the existing source dataset and checks of newly created preparation artifacts.

## Source integrity and completeness

| Check | Result |
|---|---:|
| Claim records | 100 |
| Bill text files | 100 |
| Historical CSV records | 50,000 |
| SQLite claims / history rows | 100 / 50,000 |
| Missing bill attachments | 0 |
| Claim-to-bill vendor/invoice/date/amount/category mismatches | 0 |
| Invalid or nonpositive claim amounts | 0 |
| Invalid claim bill dates | 0 |
| Unsupported claim categories | 0 |
| History duplicate vendor/invoice groups | 0 |

The source contains missing invoice numbers on CLM-0007, CLM-0029, and CLM-0061, and missing business purposes on CLM-0013 and CLM-0077. These are documented deliberate synthetic cases. A missing value that is not contradicted by its bill remains a completeness issue, not a bill mismatch.

### Duplicate invoice verification

CLM-0001 and CLM-0042 both have vendor **Metro Cabs** and invoice **INV-00001** in their JSON claim records and attached text bills. CLM-0001's bill is dated **2026-03-07** with total **₹677.15**; CLM-0042's bill is dated **2026-03-27** with total **₹1,016.00**. The later date confirms CLM-0001 as the original and CLM-0042 as the duplicate under rule B6. The split manifest places both records in the same split.

## Label and split results

| Split | Claims | APPROVE | NEEDS_INFO | REJECT |
|---|---:|---:|---:|---:|
| Development | 70 | 47 | 3 | 20 |
| Sealed test | 30 | 26 | 0 | 4 |
| **Total** | **100** | **73** | **3** | **24** |

The split is label-independent: claims are grouped by normalized nonblank vendor/invoice key, groups are shuffled with Python `random.Random(20261214)`, then groups that fit the exact 30-claim holdout are selected. The remaining 70 records form development. This keeps the verified duplicate pair together. There is no stratification or test-label-driven adjustment.

Seven employee/date meal groups exceed the ₹1,200 benchmark daily limit after combining history and claim-batch meal amounts. All meal claims in each such group are labeled REJECT with the combined total and both components in the explanation. The policy was fixed before labels were generated; no limit or rule was tuned against the test set.

## Artifact checks

- The split manifest has 100 unique claim IDs, each appearing once; it assigns 70 development and 30 sealed test claims.
- Development labels cover exactly the 70 development IDs and each has a supported decision, rule reference, and explanation.
- The sealed label file has 30 data rows and its claim IDs match the 30 test IDs in the manifest. Post-generation validation read only its IDs and row count, not individual sealed decisions or explanations. The aggregate class counts above were emitted during the one-pass label generation and were not used to revise the policy.
- The label-generation script uses read-only SQLite access. No application source was changed for this dataset task.

## Protected source fingerprints

SHA-256 before and after preparation matched:

| Existing file | SHA-256 |
|---|---|
| `data/claims/claims.json` | `da0472ce70ced563c623b6d3edacdaf259cc0b2a9c230328a5c4edbc0da07e3a` |
| `data/history/history_50000.csv` | `b01856970f9f5f492643a08bddbca9c363dd0f1bac4751dedd9b945ef38dd3ab` |
| `data/expense_claims.db` | `d52eaca106f4d7f7b479c8fdc7dee4b2e2c8c51e751d017272c3b98588046d08` |

The claims, bill files, history CSV, and SQLite database were not modified or regenerated.
