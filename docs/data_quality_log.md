# Data Quality & Quarantine Log

## Scope
- **Pipeline:** `src/generate_data.py` -> `src/run_pipeline.py` -> `src/optimize_rop.py`
- **Warehouse:** `data/processed/retail_stockout.duckdb`
- **Tests:** `src/tests/test_data_quality.py` (automated in `.github/workflows/ci.yml`)

## Rules & Quarantine Targets
| Check | Target Table | Quarantine Table | Rule |
| :--- | :--- | :--- | :--- |
| Null / Negative Qty | `fact_inventory_clean` | `quarantine_inventory` | `on_hand_qty IS NULL OR on_hand_qty < 0 OR demand_qty < 0 OR units_sold < 0` |
| Duplicate Snapshots | `fact_inventory_clean` | Deduplicated in staging | `SELECT DISTINCT` on `date`, `store_id`, `sku_id`, quantities, promo/stockout flags |
| Invalid PO Dates / Qty | `fact_po_clean` | `quarantine_po` | `received_date < order_date OR qty_ordered <= 0 OR qty_received < 0` |

## Audit Snapshot
- Raw inventory rows: `54,775` (includes 25 injected duplicates, 10 injected nulls)
- Quarantined inventory rows: `10`
- Raw PO rows: `9,712` (includes 8 injected inverted dates)
- Quarantined PO rows: `8`
