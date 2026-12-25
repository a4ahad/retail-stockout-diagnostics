import duckdb
import numpy as np
import pandas as pd
from pathlib import Path

DB_PATH = Path("data/processed/retail_stockout.duckdb")
OUT_CSV = Path("data/processed/rop_recommendations.csv")
Z_SERVICE = 1.65  # ~95% cycle service level

con = duckdb.connect(str(DB_PATH), read_only=True)

demand_df = con.execute("""
    SELECT
        f.store_id,
        f.sku_id,
        s.sku_name,
        s.category,
        s.supplier_id,
        sup.supplier_name,
        s.unit_price,
        s.reorder_point AS current_rop,
        AVG(f.demand_qty) AS avg_daily_demand,
        STDDEV_POP(f.demand_qty) AS std_daily_demand,
        SUM(f.is_stockout) AS stockout_days,
        SUM(CASE WHEN f.is_stockout = 1 THEN (f.demand_qty - f.units_sold) * s.unit_price ELSE 0 END) AS est_lost_revenue
    FROM fact_inventory_clean f
    JOIN dim_skus s USING (sku_id)
    JOIN dim_suppliers sup ON s.supplier_id = sup.supplier_id
    GROUP BY 1, 2, 3, 4, 5, 6, 7, 8
""").df()

po_df = con.execute("""
    SELECT
        store_id,
        sku_id,
        AVG(DATE_DIFF('day', order_date, received_date)) AS avg_lead_days,
        COALESCE(STDDEV_POP(DATE_DIFF('day', order_date, received_date)), 0.0) AS std_lead_days,
        AVG(CASE WHEN is_otif THEN 1.0 ELSE 0.0 END) AS otif_rate
    FROM fact_po_clean
    GROUP BY 1, 2
""").df()

con.close()

df = demand_df.merge(po_df, on=["store_id", "sku_id"], how="left")
df["avg_lead_days"] = df["avg_lead_days"].fillna(3.0)
df["std_lead_days"] = df["std_lead_days"].fillna(0.5)
df["otif_rate"] = df["otif_rate"].fillna(0.90)

sigma_d = df["std_daily_demand"].fillna(0.0)
sigma_l = df["std_lead_days"].fillna(0.0)
mu_d = df["avg_daily_demand"].fillna(0.0)
mu_l = df["avg_lead_days"].fillna(3.0)

safety_stock = Z_SERVICE * np.sqrt((mu_l * (sigma_d ** 2)) + ((mu_d ** 2) * (sigma_l ** 2)))
df["safety_stock"] = np.ceil(safety_stock).astype(int)
df["recommended_rop"] = np.ceil((mu_d * mu_l) + df["safety_stock"]).astype(int)
df["rop_delta"] = df["recommended_rop"] - df["current_rop"]

df["rev_proxy"] = df["avg_daily_demand"] * 365 * df["unit_price"]
df["rev_rank"] = df["rev_proxy"].rank(pct=True, ascending=False)
df["abc_tier"] = np.where(df["rev_rank"] <= 0.20, "A", np.where(df["rev_rank"] <= 0.50, "B", "C"))

df = df.sort_values("est_lost_revenue", ascending=False)
df.to_csv(OUT_CSV, index=False)

print(f"Wrote {len(df)} store-SKU ROP rows to {OUT_CSV}")
print(f"Total est. lost revenue: ${df['est_lost_revenue'].sum():,.2f}")
