import os
from pathlib import Path

import pandas as pd
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DATA_DIR = PROJECT_ROOT / "raw_data"
OUTPUT_DIR = PROJECT_ROOT / "clean_data"
START_DATE = pd.Timestamp(os.getenv("PROMO_ANALYTICS_START_DATE", "2023-01-01"))

REQUIRED_INPUTS = (
    "transaction_data.csv",
    "product.csv",
    "campaign_desc.csv",
    "coupon.csv",
)
missing_inputs = [name for name in REQUIRED_INPUTS if not (RAW_DATA_DIR / name).is_file()]
if missing_inputs:
    expected_files = "\n".join(f"  - {RAW_DATA_DIR / name}" for name in missing_inputs)
    raise SystemExit(
        "Required source CSV file(s) are missing:\n"
        f"{expected_files}\n"
        "Add the Dunnhumby Complete Journey source files with these names, "
        "then run this script again."
    )

# 1. Load Raw Dunnhumby Datasets
tx = pd.read_csv(RAW_DATA_DIR / "transaction_data.csv")
products = pd.read_csv(RAW_DATA_DIR / "product.csv")
camp_desc = pd.read_csv(RAW_DATA_DIR / "campaign_desc.csv")
coupons = pd.read_csv(RAW_DATA_DIR / "coupon.csv")

# 2. Unique Slicing (4 unique Store IDs from your output)
SELECTED_STORES = [356, 292, 343, 361]
tx_sub = tx[tx["STORE_ID"].isin(SELECTED_STORES)].copy()

top_products = (
    tx_sub.groupby("PRODUCT_ID")["SALES_VALUE"]
    .sum()
    .nlargest(50)
    .index
)
tx_sub = tx_sub[tx_sub["PRODUCT_ID"].isin(top_products)].copy()

# 3. Clean Negative Discount Columns
tx_sub["RETAIL_DISC_AMT"] = tx_sub["RETAIL_DISC"].abs()
tx_sub["COUPON_DISC_AMT"] = (tx_sub["COUPON_DISC"] + tx_sub["COUPON_MATCH_DISC"]).abs()
tx_sub["GROSS_SALES_AMT"] = tx_sub["SALES_VALUE"] + tx_sub["RETAIL_DISC_AMT"] + tx_sub["COUPON_DISC_AMT"]

daily_tx = (
    tx_sub.groupby(["DAY", "PRODUCT_ID", "STORE_ID"], as_index=False)
    .agg(
        UNITS_SOLD=("QUANTITY", "sum"),
        NET_SALES_AMT=("SALES_VALUE", "sum"),
        GROSS_SALES_AMT=("GROSS_SALES_AMT", "sum"),
        RETAIL_DISC_AMT=("RETAIL_DISC_AMT", "sum"),
        COUPON_DISC_AMT=("COUPON_DISC_AMT", "sum"),
    )
)

# 4. Handle Zero-Sales Days (Complete Day x Product x Store Grid)
all_days = pd.DataFrame({"DAY": range(1, 712)})
grid = (
    all_days.assign(key=1)
    .merge(pd.DataFrame({"PRODUCT_ID": top_products, "key": 1}), on="key")
    .merge(pd.DataFrame({"STORE_ID": SELECTED_STORES, "key": 1}), on="key")
    .drop("key", axis=1)
)

fact = grid.merge(daily_tx, on=["DAY", "PRODUCT_ID", "STORE_ID"], how="left").fillna(0)
fact["IS_ZERO_SALE_DAY"] = np.where(fact["UNITS_SOLD"] == 0, 1, 0)

# 5. Map Campaigns & Detect Overlapping Promotions
prod_campaigns = coupons[["PRODUCT_ID", "CAMPAIGN"]].drop_duplicates().merge(camp_desc, on="CAMPAIGN")
prod_campaigns = prod_campaigns[prod_campaigns["PRODUCT_ID"].isin(top_products)]

camp_days_list = []
for row in prod_campaigns.itertuples():
    days = range(row.START_DAY, row.END_DAY + 1)
    camp_days_list.append(pd.DataFrame({
        "PRODUCT_ID": row.PRODUCT_ID,
        "DAY": days,
        "CAMPAIGN_ID": row.CAMPAIGN
    }))

prod_day_camp = pd.concat(camp_days_list, ignore_index=True)

camp_summary = (
    prod_day_camp.groupby(["PRODUCT_ID", "DAY"], as_index=False)
    .agg(
        ACTIVE_CAMPAIGN_CNT=("CAMPAIGN_ID", "nunique"),
        PRIMARY_CAMPAIGN_ID=("CAMPAIGN_ID", "first")
    )
)

fact = fact.merge(camp_summary, on=["PRODUCT_ID", "DAY"], how="left")
fact["ACTIVE_CAMPAIGN_CNT"] = fact["ACTIVE_CAMPAIGN_CNT"].fillna(0).astype(int)
fact["PRIMARY_CAMPAIGN_ID"] = fact["PRIMARY_CAMPAIGN_ID"].fillna(0).astype(int)
fact["IS_OVERLAPPING_PROMO"] = np.where(fact["ACTIVE_CAMPAIGN_CNT"] >= 2, 1, 0)

# 6. Discount Flag & Custom Promo Tiering
total_disc = fact["RETAIL_DISC_AMT"] + fact["COUPON_DISC_AMT"]
fact["DISCOUNT_PCT"] = np.where(
    fact["GROSS_SALES_AMT"] > 0,
    np.round((total_disc / fact["GROSS_SALES_AMT"]) * 100, 2),
    0.0
)
fact["DISCOUNT_FLAG"] = np.where((total_disc > 0) | (fact["ACTIVE_CAMPAIGN_CNT"] > 0), 1, 0)

conditions = [
    fact["IS_OVERLAPPING_PROMO"] == 1,
    fact["DISCOUNT_PCT"] >= 15,
    fact["DISCOUNT_FLAG"] == 1
]
choices = ["Overlapping Promo", "High Discount (>=15%)", "Standard Promo (<15%)"]
fact["PROMO_TIER"] = np.select(conditions, choices, default="No Promo (Baseline)")

# 7. Outlier Detection (IQR Method per Product on Non-Zero Sales)
non_zero_sales = fact["NET_SALES_AMT"].where(fact["NET_SALES_AMT"] > 0)
q1 = non_zero_sales.groupby(fact["PRODUCT_ID"]).transform(lambda s: s.quantile(0.25))
q3 = non_zero_sales.groupby(fact["PRODUCT_ID"]).transform(lambda s: s.quantile(0.75))
cnt = non_zero_sales.groupby(fact["PRODUCT_ID"]).transform("count")
upper_bound = q3 + 3.0 * (q3 - q1)

fact["IS_OUTLIER_DAY"] = np.where((cnt >= 5) & (fact["NET_SALES_AMT"] > upper_bound), 1, 0)
fact = fact.rename(columns={"DAY": "DAY_ID"})

# 8. Build Dimension Tables
dim_date = pd.DataFrame({"DAY_ID": range(1, 712)})
dim_date["CALENDAR_DATE"] = START_DATE + pd.to_timedelta(dim_date["DAY_ID"] - 1, unit="D")
dim_date["WEEK_NO"] = ((dim_date["DAY_ID"] - 1) // 7) + 1
dim_date["MONTH_NO"] = dim_date["CALENDAR_DATE"].dt.month
dim_date["DAY_OF_WEEK"] = dim_date["CALENDAR_DATE"].dt.day_name()
dim_date["IS_WEEKEND"] = dim_date["CALENDAR_DATE"].dt.day_of_week.isin([5, 6]).astype(int)

dim_product = products[products["PRODUCT_ID"].isin(top_products)].copy()
dim_store = pd.DataFrame({"STORE_ID": SELECTED_STORES})

dim_campaign = camp_desc.rename(columns={"CAMPAIGN": "CAMPAIGN_ID", "DESCRIPTION": "CAMPAIGN_TYPE"}).copy()
dim_campaign["DURATION_DAYS"] = dim_campaign["END_DAY"] - dim_campaign["START_DAY"] + 1
no_camp = pd.DataFrame([{"CAMPAIGN_ID": 0, "CAMPAIGN_TYPE": "None", "START_DAY": 0, "END_DAY": 0, "DURATION_DAYS": 0}])
dim_campaign = pd.concat([no_camp, dim_campaign], ignore_index=True)

# 9. Export Clean CSVs to clean_data/
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
dim_date.to_csv(OUTPUT_DIR / "dim_date.csv", index=False)
dim_product.to_csv(OUTPUT_DIR / "dim_product.csv", index=False)
dim_store.to_csv(OUTPUT_DIR / "dim_store.csv", index=False)
dim_campaign.to_csv(OUTPUT_DIR / "dim_campaign.csv", index=False)
fact.to_csv(OUTPUT_DIR / "fact_promo_sales.csv", index=False)

# 10. Print Data Quality Summary
print("=== DATA QUALITY & ETL SUMMARY ===")
print(f"Raw Transactions Loaded     : {len(tx):,}")
print(f"Filtered Store-Product Rows : {len(tx_sub):,}")
print(f"Final Fact Table Rows       : {len(fact):,}")
print(f"Promo Flagged Rows (1)      : {fact['DISCOUNT_FLAG'].sum():,}")
print(f"Baseline Non-Promo Rows (0) : {(fact['DISCOUNT_FLAG'] == 0).sum():,}")
print(f"Overlapping Promo Days      : {fact['IS_OVERLAPPING_PROMO'].sum():,}")
print(f"Zero-Sales Days Flagged     : {fact['IS_ZERO_SALE_DAY'].sum():,}")
print(f"Outlier Spike Days Flagged  : {fact['IS_OUTLIER_DAY'].sum():,}")