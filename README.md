[![Data Quality CI](https://github.com/a4ahad/retail-stockout-diagnostics/actions/workflows/ci.yml/badge.svg)](https://github.com/a4ahad/retail-stockout-diagnostics/actions/workflows/ci.yml)
[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://retail-stockout-diagnostics-gnagwvtngbjuwcbi6bd9ut.streamlit.app/)

# Retail Supply Chain & Stockout Diagnostics

**Tech Stack:** Python 3.12 · DuckDB · Pandas · Altair · Streamlit · Pytest · GitHub Actions

An end-to-end retail supply chain analytics pipeline built around a practical analytics workflow—**gather data, clean & quarantine, ask questions, uncover insights, optimize, and ship**—to diagnose stockout root causes, score supplier OTIF reliability, and calculate 95% cycle service-level Reorder Points (ROP) and safety stock.

👉 **Live Dashboard:** [retail-stockout-diagnostics-gnagwvtngbjuwcbi6bd9ut.streamlit.app](https://retail-stockout-diagnostics-gnagwvtngbjuwcbi6bd9ut.streamlit.app/)

![Dashboard Charts Preview](docs/dashboard_preview.png)

## Core Questions & Key Findings
* **How much revenue is leaking to stockouts?** **$1.52M** estimated lost revenue across **7,734** stockout SKU-days (`150` store-SKU pairs).
* **What is the primary root cause?** **Under-Set Reorder Points (ROP)** drive the largest share of lost revenue (~$1.0M+), ahead of supplier delays/short-ships and demand spikes/promo lifts.
* **Which suppliers create replenishment risk?** **Supplier OTIF averages 77.5%** across vendors, with **NorthStar Imports** flagging at **50.0% OTIF** (`0.82` avg. delay days across `288` POs).

## End-to-End Workflow
1. **Gather Data (`src/generate_data.py`):** Generates deterministically seeded daily inventory (`54,775` rows) and PO logs (`9,712` rows) with injected dirty records.
2. **Clean & Quarantine (`src/run_pipeline.py`):** Loads DuckDB staging tables, routes nulls, duplicates, and invalid dates into quarantine tables, and exposes clean analytical views.
3. **Test & Guardrail (`src/tests/test_data_quality.py` + CI):** Runs automated `pytest` data quality checks on every push via GitHub Actions.
4. **Optimize (`src/optimize_rop.py`):** Applies ABC tiering and computes 95% service-level safety stock and ROP recalibrations.
5. **Explore & Act (`dashboard/app.py`):** Interactive Streamlit dashboard with sidebar `ABC Tier` and `Store` pill filters, bordered KPI cards with deltas/tooltips, and Altair diagnostics charts (configured with `labelOverlap=False`, categorical root-cause colors, and a red-yellow-green OTIF scale).

## Business Recommendations
* **Prioritize Tier-A ROP Recalibration:** Recalculate reorder points on high-loss Tier-A store-SKU pairs first using the optimizer output.
* **Vendor Scorecard Review:** Put **NorthStar Imports** on corrective review for late/short-shipped POs and reassess buffer coverage for exposed SKUs.
* **Continuous Monitoring:** Keep the DuckDB + `pytest` pipeline scheduled so OTIF drops and stale ROPs surface before stockouts compound.

## Data Quality & Methodology
* **Reproducible Synthetic Data:** Uses deterministic seeding so anyone can reproduce the database, quarantine logs, and ROP table from scratch.
* **Cloud First-Boot Fallback:** Because processed artifacts under `data/processed/` are excluded from Git, `dashboard/app.py` automatically runs the generator, DuckDB pipeline, and ROP optimizer if missing on first cloud boot.

## Architecture
```text
src/generate_data.py            # Synthetic retail inventory & PO generator with dirty records
src/run_pipeline.py             # DuckDB staging, quarantine tables, and analytical views
src/optimize_rop.py             # ABC tiering + 95% service-level safety stock & ROP recalibration
src/tests/test_data_quality.py  # Automated pytest data quality assertions
dashboard/app.py                # Interactive Streamlit + Altair diagnostics dashboard
.github/workflows/ci.yml        # GitHub Actions CI running pipeline + optimizer + pytest on push
docs/                           # Data quality log, executive brief, and dashboard screenshots
```

## Quickstart
```bash
# 1. Setup virtual environment
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest

# 2. Gather, clean, optimize, and verify
python3 src/generate_data.py
python3 src/run_pipeline.py
python3 src/optimize_rop.py
pytest -v

# 3. Launch dashboard
.venv/bin/python -m streamlit run dashboard/app.py
```

## Documentation
* [Executive Brief](docs/executive_brief.md)
* [Data Quality Log](docs/data_quality_log.md)
