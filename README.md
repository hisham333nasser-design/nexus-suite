# Nexus Suite

**Internal finance operations toolkit — public demo.**

Nexus is the finance-ops suite I build and use daily: AP × ETA invoice
reconciliation, weekly cash-outflow reporting, landed-cost allocation and
audit-ready exports on top of Odoo. This repository is a self-contained,
runnable demo of the core engines, populated by a seeded generator with
**synthetic data** (no real company, vendor, invoice or amount).

<p align="left">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white">
  <img alt="CI" src="https://github.com/hisham333nasser-design/nexus-suite/actions/workflows/ci.yml/badge.svg">
  <img alt="tests" src="https://img.shields.io/badge/tests-45%20passing-37d67a">
  <img alt="dependencies" src="https://img.shields.io/badge/dependencies-none-4cc9f0">
  <img alt="license" src="https://img.shields.io/badge/license-MIT-8fa3c1">
</p>

![Nexus dashboard](docs/dashboard.png)

**Live demo:** <https://hisham333nasser-design.github.io/nexus-suite/>

## What it does

| Engine | Output |
|---|---|
| **AP × ETA reconciliation** | Every Odoo vendor bill matched against incoming tax-authority e-invoices; 8 verdicts (matched, amount mismatch, reference mismatch, duplicate, missing in Odoo, Odoo only, rejected, cancelled) with per-document audit rows. |
| **Weekly cash outflow** | ISO-week cash out by project, cost centre, client and purchase order, plus KPI totals. |
| **Landed cost** | Import charges (freight, customs, VAT, documentation, customs window) allocated to shipment lines by value, quantity or weight; true landed unit cost and margin per item. |
| **Charge allocation** | Exact-cent allocation of invoice/RFQ-level charges across items using the largest-remainder method. |
| **Reporting** | A dependency-free HTML dashboard and CSV exports, generated from the same queries the CLI prints. |

## Quickstart

No installation, no dependencies beyond the Python standard library
(Python 3.10+).

```powershell
git clone https://github.com/hisham333nasser-design/nexus-suite.git
cd nexus-suite

python -m nexus demo        # generate a workspace, run every report, write out/
python -m nexus bench       # time each pipeline stage
python -m unittest discover -s tests -v
```

`python -m nexus demo --bills 48000 --out out` scales the synthetic workspace
up (or down) with the same deterministic seed.

## Performance

Wall-clock on the development machine (Windows 11, Python 3.12, SQLite 3.49).
The pipeline is linear in the number of documents: one indexed SQL pass per
report and a single hash-index pass for matching.

| Workspace | Documents | Full pipeline |
|---|---:|---:|
| 12,000 bills | 56,467 | **0.8 s** |
| 48,000 bills | 226,026 | **4.5 s** |

Core stages at 48k bills:

| Stage | Time |
|---|---:|
| Generate workspace | 1,751 ms |
| AP × ETA reconcile | 564 ms |
| Weekly outflow | 162 ms |
| Outflow by project / cost centre / client / PO | 21 ms each |
| Landed cost (all shipments) | 111 ms |
| Dashboard HTML | 1,873 ms |

## Architecture

```mermaid
flowchart LR
    GEN[Seeded generator<br/>synthetic Odoo-like data] --> DB[(SQLite<br/>indexed schema)]
    DB --> MATCH[AP x ETA matcher<br/>normalize -> hash indexes -> 1 pass]
    DB --> OUT[Cash outflow<br/>1 SQL join -> ISO weeks]
    DB --> LC[Landed cost<br/>charge split -> exact cents]
    MATCH --> REP[Dashboard + CSV]
    OUT --> REP
    LC --> REP
    REP --> OUTDIR[out/dashboard.html<br/>out/*.csv]
```

Everything runs in one process against one SQLite file (or `:memory:`), so a
full report is a single command with no services to start.

## Design notes

- **Exact-cent allocations.** Splitting 305.00 EGP of import charges across
  weighted lines must still add back to 305.00. `allocate_amounts` uses
  largest-remainder rounding and is covered by tests for awkward totals
  (`0.01`, `7.77`, `123.456`, `99,999.99`).
- **Money compared in integer cents.** Float subtraction flips verdicts at
  exactly one cent (`100.01 - 100.00 = 0.010000000000005`), so tolerance
  checks convert to cents first.
- **Reference normalisation.** Case, separators, leading zeros per segment and
  invisible Arabic diacritics are folded before comparing; the original text is
  kept in every result row for the audit trail.
- **No hidden state.** Every report is a pure function of the SQLite
  workspace, so tests build tiny fixtures and the bench rebuilds the world
  from a seed.

## Project layout

```
nexus/
  db.py            SQLite schema, pragmas and indexes
  synth.py         deterministic synthetic workspace generator
  normalize.py     reference / tax-id / money normalisation
  eta_match.py     AP x ETA matching engine and verdicts
  outflow.py       weekly and per-dimension cash outflow
  landed_cost.py   import-charge allocation and margins
  allocate.py      exact-cent largest-remainder allocation
  report.py        HTML dashboard and CSV export
  bench.py         staged micro-benchmark
  cli.py           python -m nexus demo | bench
tests/             45 unit + performance-regression tests
docs/              dashboard screenshot, matching rules
.github/           CI workflow (Ubuntu + Windows, 3.10 + 3.12)
```

## Data disclaimer

Every figure in this repository is fabricated by `nexus/synth.py` from a fixed
seed. Names such as "Nile Delta Trading Co." or "PRJ-001" are generated
placeholders. Nothing here reproduces a real ledger, supplier, client or price.

## License

MIT © Hisham Nasser
