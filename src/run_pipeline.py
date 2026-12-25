import duckdb
from pathlib import Path

DB_PATH = Path("data/processed/retail_stockout.duckdb")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)
if DB_PATH.exists():
    DB_PATH.unlink()

con = duckdb.connect(str(DB_PATH))

con.execute("""
-- 1. Staging & Quarantine (Data Quality Layer)
CREATE TABLE raw_inventory AS SELECT * FROM read_csv_auto('data/raw/daily_inventory.csv', header=true);
CREATE TABLE raw_po AS SELECT * FROM read_csv_auto('data/raw/purchase_orders.csv', header=true);
CREATE TABLE dim_stores AS SELECT * FROM read_csv_auto('data/raw/stores.csv', header=true);
CREATE TABLE dim_suppliers AS SELECT * FROM read_csv_auto('data/raw/suppliers.csv', header=true);
CREATE TABLE dim_skus AS SELECT * FROM read_csv_auto('data/raw/skus.csv', header=true);

CREATE TABLE quarantine_inventory AS
SELECT *, 'null_or_negative_qty' AS reason
FROM raw_inventory
WHERE on_hand_qty IS NULL OR on_hand_qty < 0 OR demand_qty < 0 OR units_sold < 0;

CREATE TABLE quarantine_po AS
SELECT *, 'received_before_order' AS reason
FROM raw_po
WHERE CAST(received_date AS DATE) < CAST(order_date AS DATE)
   OR qty_ordered <= 0 OR qty_received < 0;

CREATE TABLE fact_inventory_clean AS
WITH deduped AS (
    SELECT DISTINCT
        CAST(date AS DATE) AS date,
        store_id,
        sku_id,
        CAST(on_hand_qty AS INTEGER) AS on_hand_qty,
        CAST(demand_qty AS INTEGER) AS demand_qty,
        CAST(units_sold AS INTEGER) AS units_sold,
        CAST(is_promo AS INTEGER) AS is_promo,
        CAST(is_stockout AS INTEGER) AS is_stockout
    FROM raw_inventory
    WHERE on_hand_qty IS NOT NULL AND on_hand_qty >= 0
      AND demand_qty >= 0 AND units_sold >= 0
)
SELECT * FROM deduped;

CREATE TABLE fact_po_clean AS
SELECT
    po_id, store_id, sku_id, supplier_id,
    CAST(order_date AS DATE) AS order_date,
    CAST(expected_date AS DATE) AS expected_date,
    CAST(received_date AS DATE) AS received_date,
    CAST(qty_ordered AS INTEGER) AS qty_ordered,
    CAST(qty_received AS INTEGER) AS qty_received,
    DATE_DIFF('day', CAST(expected_date AS DATE), CAST(received_date AS DATE)) AS delay_days,
    (CAST(received_date AS DATE) <= CAST(expected_date AS DATE) AND qty_received >= qty_ordered) AS is_otif
FROM raw_po
WHERE CAST(received_date AS DATE) >= CAST(order_date AS DATE)
  AND qty_ordered > 0 AND qty_received >= 0;

-- 2. KPI Summary & Root-Cause Attribution
CREATE OR REPLACE VIEW v_sku_abc_xyz AS
WITH sku_stats AS (
    SELECT
        f.sku_id,
        SUM(f.units_sold * s.unit_price) AS revenue,
        AVG(f.demand_qty) AS avg_demand,
        STDDEV_POP(f.demand_qty) AS std_demand
    FROM fact_inventory_clean f
    JOIN dim_skus s USING (sku_id)
    GROUP BY 1
),
ranked AS (
    SELECT
        *,
        CUME_DIST() OVER (ORDER BY revenue DESC) AS rev_pct_rank,
        CASE WHEN avg_demand > 0 THEN std_demand / avg_demand ELSE 999 END AS cv
    FROM sku_stats
)
SELECT
    sku_id,
    ROUND(revenue, 2) AS revenue,
    CASE WHEN rev_pct_rank <= 0.20 THEN 'A' WHEN rev_pct_rank <= 0.50 THEN 'B' ELSE 'C' END AS abc_tier,
    CASE WHEN cv < 0.50 THEN 'X' WHEN cv <= 1.00 THEN 'Y' ELSE 'Z' END AS xyz_tier
FROM ranked;

CREATE OR REPLACE VIEW v_root_cause_summary AS
WITH po_health AS (
    SELECT
        store_id, sku_id,
        AVG(CASE WHEN NOT is_otif THEN 1.0 ELSE 0.0 END) AS late_po_rate
    FROM fact_po_clean
    GROUP BY 1, 2
),
stockout_rows AS (
    SELECT
        f.*,
        s.unit_price, s.reorder_point, s.base_daily_demand,
        COALESCE(p.late_po_rate, 0) AS late_po_rate,
        CASE
            WHEN COALESCE(p.late_po_rate, 0) >= 0.25 THEN 'Supplier Delay / Short-Ship'
            WHEN f.is_promo = 1 THEN 'Demand Spike / Promo Lift'
            ELSE 'Under-Set Reorder Point (ROP)'
        END AS root_cause
    FROM fact_inventory_clean f
    JOIN dim_skus s USING (sku_id)
    LEFT JOIN po_health p USING (store_id, sku_id)
    WHERE f.is_stockout = 1
)
SELECT
    root_cause,
    COUNT(*) AS stockout_sku_days,
    ROUND(SUM((demand_qty - units_sold) * unit_price), 2) AS est_lost_revenue
FROM stockout_rows
GROUP BY 1
ORDER BY est_lost_revenue DESC;
""")

print("Quarantined POs:", con.execute("SELECT COUNT(*) FROM quarantine_po").fetchone()[0])
print("Quarantined Inv:", con.execute("SELECT COUNT(*) FROM quarantine_inventory").fetchone()[0])
print("Clean Inv Rows:", con.execute("SELECT COUNT(*) FROM fact_inventory_clean").fetchone()[0])
print("\nRoot Cause Summary:")
print(con.execute("SELECT * FROM v_root_cause_summary").df().to_string(index=False))
con.close()
