from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "clean_data"
REQUIRED_COLUMNS = {
    "dim_date.csv": {"DAY_ID"},
    "dim_product.csv": {"PRODUCT_ID"},
    "dim_store.csv": {"STORE_ID"},
    "dim_campaign.csv": {"CAMPAIGN_ID"},
    "fact_promo_sales.csv": {
        "DAY_ID",
        "PRODUCT_ID",
        "STORE_ID",
        "UNITS_SOLD",
        "NET_SALES_AMT",
        "GROSS_SALES_AMT",
        "RETAIL_DISC_AMT",
        "COUPON_DISC_AMT",
        "IS_ZERO_SALE_DAY",
        "ACTIVE_CAMPAIGN_CNT",
        "PRIMARY_CAMPAIGN_ID",
        "IS_OVERLAPPING_PROMO",
        "DISCOUNT_FLAG",
        "IS_OUTLIER_DAY",
    },
}


def fail(message: str) -> None:
    raise SystemExit(f"Validation failed: {message}")


def load_csv(filename: str) -> pd.DataFrame:
    path = DATA_DIR / filename
    if not path.is_file():
        fail(f"missing file: {path}")

    frame = pd.read_csv(path, keep_default_na=filename != "dim_campaign.csv")
    missing_columns = REQUIRED_COLUMNS[filename] - set(frame.columns)
    if missing_columns:
        fail(f"{filename} is missing columns: {', '.join(sorted(missing_columns))}")
    if frame.empty:
        fail(f"{filename} has no data rows")
    if filename == "fact_promo_sales.csv" and frame.isna().any().any():
        fail(f"{filename} contains null values")
    return frame


def validate() -> None:
    date = load_csv("dim_date.csv")
    product = load_csv("dim_product.csv")
    store = load_csv("dim_store.csv")
    campaign = load_csv("dim_campaign.csv")
    fact = load_csv("fact_promo_sales.csv")

    dimensions = (
        (date, "DAY_ID", "dim_date.csv"),
        (product, "PRODUCT_ID", "dim_product.csv"),
        (store, "STORE_ID", "dim_store.csv"),
        (campaign, "CAMPAIGN_ID", "dim_campaign.csv"),
    )
    for dimension, key, filename in dimensions:
        if dimension[key].isna().any() or dimension[key].astype(str).str.strip().eq("").any():
            fail(f"{filename} contains null {key} values")
        if dimension[key].duplicated().any():
            fail(f"{filename} contains duplicate {key} values")

    grain = ["DAY_ID", "PRODUCT_ID", "STORE_ID"]
    if fact.duplicated(grain).any():
        fail("fact table contains duplicate day-product-store rows")

    expected_rows = len(date) * len(product) * len(store)
    if len(fact) != expected_rows:
        fail(f"fact table has {len(fact)} rows; expected {expected_rows} for the full grid")

    foreign_keys = (
        ("DAY_ID", date["DAY_ID"], "dim_date.csv"),
        ("PRODUCT_ID", product["PRODUCT_ID"], "dim_product.csv"),
        ("STORE_ID", store["STORE_ID"], "dim_store.csv"),
        ("PRIMARY_CAMPAIGN_ID", campaign["CAMPAIGN_ID"], "dim_campaign.csv"),
    )
    for column, valid_values, dimension_name in foreign_keys:
        if not fact[column].isin(valid_values).all():
            fail(f"fact table contains {column} values absent from {dimension_name}")

    binary_flags = ("IS_ZERO_SALE_DAY", "IS_OVERLAPPING_PROMO", "DISCOUNT_FLAG", "IS_OUTLIER_DAY")
    for column in binary_flags:
        if not fact[column].isin([0, 1]).all():
            fail(f"{column} must contain only 0 or 1")

    expected_zero_flag = fact["UNITS_SOLD"].eq(0).astype(int)
    if not fact["IS_ZERO_SALE_DAY"].eq(expected_zero_flag).all():
        fail("IS_ZERO_SALE_DAY does not match UNITS_SOLD")

    expected_overlap_flag = fact["ACTIVE_CAMPAIGN_CNT"].ge(2).astype(int)
    if not fact["IS_OVERLAPPING_PROMO"].eq(expected_overlap_flag).all():
        fail("IS_OVERLAPPING_PROMO does not match ACTIVE_CAMPAIGN_CNT")

    expected_discount_flag = (
        fact["RETAIL_DISC_AMT"].add(fact["COUPON_DISC_AMT"]).gt(0)
        | fact["ACTIVE_CAMPAIGN_CNT"].gt(0)
    ).astype(int)
    if not fact["DISCOUNT_FLAG"].eq(expected_discount_flag).all():
        fail("DISCOUNT_FLAG does not match discounts and active campaigns")

    expected_gross_sales = (
        fact["NET_SALES_AMT"] + fact["RETAIL_DISC_AMT"] + fact["COUPON_DISC_AMT"]
    )
    if not (fact["GROSS_SALES_AMT"] - expected_gross_sales).abs().le(0.011).all():
        fail("GROSS_SALES_AMT does not reconcile to net sales and discounts")

    print(
        "Validation passed: "
        f"{len(fact):,} fact rows, "
        f"{len(date):,} dates, "
        f"{len(product):,} products, "
        f"{len(store):,} stores, "
        f"{len(campaign):,} campaigns."
    )


if __name__ == "__main__":
    validate()
