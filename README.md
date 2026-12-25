[![Data Quality CI](https://github.com/a4ahad/retail-stockout-diagnostics/actions/workflows/ci.yml/badge.svg)](https://github.com/a4ahad/retail-stockout-diagnostics/actions/workflows/ci.yml)
[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://retail-stockout-diagnostics-gnagwvtngbjuwcbi6bd9ut.streamlit.app/)

# Retail Supply Chain & Stockout Diagnostics

**Tech Stack:** Python 3.12 · DuckDB · Pandas · Altair · Streamlit · Pytest · GitHub Actions

An end-to-end retail supply chain analytics pipeline that diagnoses stockout root causes, scores supplier OTIF reliability, and computes 95% cycle service-level Reorder Point (ROP) and safety-stock recommendations.

👉 **Live Dashboard:** [retail-stockout-diagnostics.streamlit.app](https://retail-stockout-diagnostics-gnagwvtngbjuwcbi6bd9ut.streamlit.app/)

## Key Findings
* **$1.52M** estimated lost revenue across **7,734** stockout SKU-days (`150` store-SKU pairs).
* **Under-Set Reorder Points (ROP)** are the primary driver of lost revenue (~$1.0M+), ahead of supplier delays/short-ships and demand spikes.
* **Supplier OTIF averages 77.5%** across vendors, with **NorthStar Imports** flagging at **50.0% OTIF** (`0.82` avg. delay days across `288` POs).

## Business Recommendations
* **Prioritize Tier-A ROP Recalibration:** Update reorder points on the highest-loss Tier-A store-SKU pairs first using the generated `rop_recommendations.csv` schedule.
* **Vendor Scorecard Review:** Place **NorthStar Imports** on a corrective review focused on late/short-shipped POs, and shift critical replenishment buffers where feasible.
* **Automated Monitoring:** Schedule the DuckDB pipeline and `pytest` checks to flag OTIF drops and stale ROP settings before stockouts compound.

## Data Quality & Methodology
* **Synthetic & Reproducible:** Built on a deterministically seeded synthetic retail dataset (`54,775` daily inventory rows, `9,712` purchase orders) with intentionally injected dirty records.
* **Quarantine & Testing:** Invalid dates, nulls, and duplicate records are isolated into DuckDB quarantine tables before reaching analytical views, with automated `pytest` assertions running in GitHub Actions CI on every push.

## Architecture
```text
src/generate_data.py            # Synthetic retail inventory & PO generator with dirty records
src/run_pipeline.py             # DuckDB staging, quarantine tables, and analytical views
src/optimize_rop.py             # ABC tiering + 95% service-level safety stock & ROP recalibration
src/tests/test_data_quality.py  # Automated pytest data quality assertions
dashboard/app.py                # Interactive Streamlit + Altair diagnostics dashboard
.github/workflows/ci.yml        # GitHub Actions CI running pipeline + optimizer + pytest on push
docs/                           # Data quality log & executive brief
```

## Quickstart
```bash
# 1. Setup virtual environment
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt pytest

# 2. Run pipeline, ROP optimizer, and tests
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
