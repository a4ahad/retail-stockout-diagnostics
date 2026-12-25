[![Data Quality CI](https://github.com/a4ahad/retail-stockout-diagnostics/actions/workflows/ci.yml/badge.svg)](https://github.com/a4ahad/retail-stockout-diagnostics/actions/workflows/ci.yml)

# Retail Supply Chain & Stockout Diagnostics

An end-to-end retail supply chain analytics pipeline that diagnoses stockout root causes, scores supplier OTIF reliability, and computes 95% cycle service-level Reorder Point (ROP) and safety-stock recommendations.

## Key Findings
* **$1.52M** estimated lost revenue across **7,734** stockout SKU-days (`150` store-SKU pairs)[cite: 2].
* **Under-Set Reorder Points (ROP)** are the primary driver of lost revenue (~$1.0M+), ahead of supplier delays/short-ships and demand spikes[cite: 1].
* **Supplier OTIF averages 77.5%** across vendors, with **NorthStar Imports** flagging at **50.0% OTIF** (`0.82` avg. delay days across `288` POs)[cite: 1, 2].

## Architecture
```text
src/generate_data.py        # Synthetic retail inventory (54,775 rows) & PO data (9,712 rows) with injected dirty records
src/run_pipeline.py         # DuckDB staging, quarantine tables (invalid dates/nulls/dupes), and analytical views
src/optimize_rop.py         # ABC tiering + 95% service-level safety stock & ROP recalibration
src/tests/test_data_quality.py  # Automated pytest data quality assertions
dashboard/app.py            # Interactive Streamlit + Altair diagnostics dashboard
.github/workflows/ci.yml    # GitHub Actions CI running pipeline + optimizer + pytest on every push
docs/                       # Data quality log & executive brief
# 1. Setup virtual environment
python3 -m venv .venv
source .venv/bin/activate
pip install duckdb pandas numpy pytest streamlit altair

# 2. Run pipeline, ROP optimizer, and tests
python3 src/generate_data.py
python3 src/run_pipeline.py
python3 src/optimize_rop.py
pytest -v

# 3. Launch dashboard
.venv/bin/python -m streamlit run dashboard/app.pyDocumentation
Executive Brief

Data Quality Log
