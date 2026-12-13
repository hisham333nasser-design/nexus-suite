# Matching rules

The reconciliation engine compares Odoo vendor bills with incoming Egyptian
Tax Authority (ETA) e-invoices. Both sides come from systems that disagree
about cosmetic details, so comparison happens on normalized values while the
originals are preserved in every result row.

## Normalization

| Field | Rule | Example |
|---|---|---|
| Reference | NFKC, upper-case, separators (`space / _ \ - .`) folded, leading zeros removed per numeric segment, Arabic diacritics and tatweel stripped | `bill/2026/000042`, `BILL-2026-42`, `Bill 2026 0042` → `BILL202642` |
| Tax ID | digits only | `600-123-456` → `600123456` |
| Amount | rounded to integer cents before comparison | `100.01` vs `100.00` differ by one cent |

## Verdicts

Each bill is matched at most once and each ETA document is consumed at most
once, in this order:

1. **MATCHED** — same issuer, same normalized reference, amount within one cent.
2. **DUPLICATE** — the portal holds more than one document with the same
   issuer + normalized reference (the extra copies surface as
   `MISSING_IN_ODOO`).
3. **AMOUNT_MISMATCH** — same issuer and reference, amount outside tolerance.
4. **REFERENCE_MISMATCH** — same issuer and exact amount, but the reference
   differs (renamed or re-entered invoice).
5. **ODOO_ONLY** — the bill has no counterpart on the portal.
6. **ETA_REJECTED / ETA_CANCELLED** — leftover portal documents whose status
   is not valid.
7. **MISSING_IN_ODOO** — leftover valid portal documents with no bill at all.

## Complexity

Both sides are loaded once, indexed into hash maps by
`(issuer, reference)` and `(issuer, amount)`, then a single pass over the
bills consumes matches. The engine is O(bills + ETA documents) time and
memory, which is why 12k bills against 11.5k portal documents reconciles in
roughly a tenth of a second on a laptop.
