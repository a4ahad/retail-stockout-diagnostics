# Executive Brief: Retail Stockout & ROP Recalibration

## Decision Question
Which SKUs, stores, and suppliers are driving preventable stockouts—and how should reorder points (ROP) and safety stock be updated to recover lost revenue without over-ordering slow movers?

## What to Look For in Your Run Output
- **Supplier reliability gap:** Compare `NorthStar Imports` (72% baseline reliability) against `Ontario Fresh Co` (96%) in `fact_po_clean` / `v_root_cause_summary`.
- **Root-cause mix:** Check `est_lost_revenue` across **Supplier Delay / Short-Ship**, **Demand Spike / Promo Lift**, and **Under-Set Reorder Point (ROP)**.
- **Immediate action queue:** Open `data/processed/rop_recommendations.csv`, filter `abc_tier == 'A'`, and sort by `est_lost_revenue` descending to prioritize `rop_delta` updates.

## Recommended Next Actions
1. Raise ROP and review vendor SLA penalties on high-loss `A`-tier store-SKU pairs with chronic late POs.
2. Add pre-event safety buffers only for promo-sensitive SKUs rather than blanket across all 30 SKUs.
3. Re-run `python3 src/run_pipeline.py && python3 src/optimize_rop.py && pytest -v` after any parameter change.

## Limitations & Blind Spots
- Simulated demand, promo spikes, and PO delays—not live POS or ERP feeds.
- Does not model shelf-space limits, customer substitution, markdowns, or warehouse holding/spoilage costs.
