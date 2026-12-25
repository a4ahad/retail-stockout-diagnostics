import numpy as np
import pandas as pd
from pathlib import Path

RNG = np.random.default_rng(42)
RAW_DIR = Path("data/raw")
RAW_DIR.mkdir(parents=True, exist_ok=True)

# 1. Dimensions: Stores, Suppliers, SKUs
stores = pd.DataFrame([
    ("S01", "Toronto Downtown", "Urban"),
    ("S02", "Oakville", "Suburban"),
    ("S03", "Burlington", "Suburban"),
    ("S04", "Hamilton", "Regional"),
    ("S05", "Ottawa East", "Regional"),
], columns=["store_id", "store_name", "region_type"])

suppliers = pd.DataFrame([
    ("V01", "Maple Logistics", 3, 0.94),
    ("V02", "Great Lakes Foods", 5, 0.88),
    ("V03", "NorthStar Imports", 7, 0.72),   # Chronic late/short-ship vendor
    ("V04", "Ontario Fresh Co", 2, 0.96),
], columns=["supplier_id", "supplier_name", "expected_lead_days", "reliability_rate"])

categories = ["Beverages", "Snacks", "Household", "Pantry", "Personal Care"]
skus = []
for i in range(1, 31):
    cat = categories[(i - 1) % len(categories)]
    sup = suppliers.iloc[RNG.integers(0, len(suppliers))]
    unit_cost = round(float(RNG.uniform(1.8, 18.0)), 2)
    unit_price = round(unit_cost * float(RNG.uniform(1.35, 1.85)), 2)
    base_demand = round(float(RNG.uniform(4, 28)), 1)
    # Deliberately set tighter reorder points on some SKUs to simulate under-set ROP
    rop_factor = RNG.choice([0.7, 1.0, 1.25], p=[0.30, 0.45, 0.25])
    reorder_point = max(5, int(base_demand * sup["expected_lead_days"] * rop_factor))
    order_qty = max(20, int(base_demand * sup["expected_lead_days"] * 2.0))
    skus.append((
        f"SKU{i:03d}", f"{cat} Item {i:02d}", cat, sup["supplier_id"],
        unit_cost, unit_price, base_demand, reorder_point, order_qty
    ))

skus_df = pd.DataFrame(skus, columns=[
    "sku_id", "sku_name", "category", "supplier_id",
    "unit_cost", "unit_price", "base_daily_demand", "reorder_point", "order_qty"
])

# 2. Daily Inventory, Sales & Purchase Orders (2025-01-01 to 2025-12-31)
dates = pd.date_range("2025-01-01", "2025-12-31", freq="D")
sup_map = suppliers.set_index("supplier_id").to_dict("index")

inventory_rows = []
po_rows = []
po_counter = 1

for _, store in stores.iterrows():
    store_mult = {"Urban": 1.25, "Suburban": 1.0, "Regional": 0.9}[store["region_type"]]
    for _, sku in skus_df.iterrows():
        on_hand = int(sku["order_qty"] * 1.1)
        open_pos = []  # list of (arrival_date, qty, po_id)
        sup = sup_map[sku["supplier_id"]]

        for d in dates:
            # Receive any POs arriving today
            arriving = [p for p in open_pos if p[0] == d]
            received_today = sum(p[1] for p in arriving)
            on_hand += received_today
            open_pos = [p for p in open_pos if p[0] != d]

            # Demand with weekend boost + occasional promo spikes
            is_weekend = d.dayofweek >= 5
            is_promo = RNG.random() < 0.05
            season_mult = 1.18 if d.month in (11, 12) else (1.08 if d.month in (6, 7) else 1.0)
            lam = sku["base_daily_demand"] * store_mult * season_mult * (1.2 if is_weekend else 1.0) * (1.9 if is_promo else 1.0)
            demand = int(RNG.poisson(max(0.5, lam)))

            sold = min(on_hand, demand)
            on_hand -= sold
            is_stockout = int(on_hand == 0 and demand > sold)

            # Place PO if inventory position <= reorder point
            in_transit = sum(p[1] for p in open_pos)
            if (on_hand + in_transit) <= sku["reorder_point"] and len(open_pos) == 0:
                expected_lead = int(sup["expected_lead_days"])
                on_time = RNG.random() < sup["reliability_rate"]
                delay = 0 if on_time else int(RNG.integers(1, 6))
                actual_lead = expected_lead + delay
                short_ship_mult = 1.0 if RNG.random() < sup["reliability_rate"] else float(RNG.uniform(0.65, 0.9))
                qty_ordered = int(sku["order_qty"] * store_mult)
                qty_received = max(1, int(round(qty_ordered * short_ship_mult)))

                arrival_date = d + pd.Timedelta(days=actual_lead)
                po_id = f"PO{po_counter:06d}"
                po_counter += 1
                open_pos.append((arrival_date, qty_received, po_id))

                po_rows.append((
                    po_id, store["store_id"], sku["sku_id"], sku["supplier_id"],
                    d.date(), (d + pd.Timedelta(days=expected_lead)).date(),
                    arrival_date.date(), qty_ordered, qty_received
                ))

            inventory_rows.append((
                d.date(), store["store_id"], sku["sku_id"],
                on_hand, demand, sold, is_promo, is_stockout
            ))

inv_df = pd.DataFrame(inventory_rows, columns=[
    "date", "store_id", "sku_id", "on_hand_qty", "demand_qty", "units_sold", "is_promo", "is_stockout"
])
po_df = pd.DataFrame(po_rows, columns=[
    "po_id", "store_id", "sku_id", "supplier_id",
    "order_date", "expected_date", "received_date", "qty_ordered", "qty_received"
])

# 3. Inject a few realistic dirty records for the data quality layer to catch
dup_rows = inv_df.sample(25, random_state=42)
inv_dirty = pd.concat([inv_df, dup_rows], ignore_index=True)
inv_dirty.loc[inv_dirty.sample(10, random_state=7).index, "on_hand_qty"] = None

po_dirty = po_df.copy()
bad_po_idx = po_dirty.sample(8, random_state=13).index
po_dirty.loc[bad_po_idx, "received_date"] = pd.to_datetime(po_dirty.loc[bad_po_idx, "order_date"]) - pd.Timedelta(days=2)

# Save CSVs
stores.to_csv(RAW_DIR / "stores.csv", index=False)
suppliers.to_csv(RAW_DIR / "suppliers.csv", index=False)
skus_df.to_csv(RAW_DIR / "skus.csv", index=False)
inv_dirty.to_csv(RAW_DIR / "daily_inventory.csv", index=False)
po_dirty.to_csv(RAW_DIR / "purchase_orders.csv", index=False)

print(f"Generated: {len(inv_dirty):,} inventory rows (25 dupes, 10 nulls) and {len(po_dirty):,} POs (8 bad dates).")
