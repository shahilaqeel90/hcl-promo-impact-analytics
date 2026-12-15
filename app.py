from pathlib import Path

import pandas as pd
import streamlit as st


PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "clean_data"


@st.cache_data
def load_data() -> pd.DataFrame:
    fact = pd.read_csv(DATA_DIR / "fact_promo_sales.csv")
    dim_date = pd.read_csv(DATA_DIR / "dim_date.csv")
    dim_product = pd.read_csv(DATA_DIR / "dim_product.csv")
    dim_store = pd.read_csv(DATA_DIR / "dim_store.csv")

    dim_date["CALENDAR_DATE"] = pd.to_datetime(dim_date["CALENDAR_DATE"])

    data = fact.merge(dim_date, on="DAY_ID", how="left")
    data = data.merge(
        dim_product[
            ["PRODUCT_ID", "MANUFACTURER", "DEPARTMENT", "BRAND",
             "COMMODITY_DESC", "SUB_COMMODITY_DESC", "CURR_SIZE_OF_PRODUCT"]
        ],
        on="PRODUCT_ID",
        how="left",
    )
    data = data.merge(dim_store, on="STORE_ID", how="left")
    return data


st.set_page_config(
    page_title="Promotion Impact Analytics",
    page_icon=":material/analytics:",
    layout="wide",
)

st.title("Promotion impact analytics")
st.caption(
    "Descriptive comparison of promotional and baseline sales. "
    "Results do not establish causal impact."
)

data = load_data()

with st.sidebar:
    st.header("Filters")

    min_date = data["CALENDAR_DATE"].min().date()
    max_date = data["CALENDAR_DATE"].max().date()
    date_range = st.date_input(
        "Date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
    )

    stores = sorted(data["STORE_ID"].dropna().unique().tolist())
    selected_stores = st.pills(
        "Stores",
        stores,
        selection_mode="multi",
        default=stores,
    )

    promo_tiers = sorted(data["PROMO_TIER"].dropna().unique())
    selected_tiers = st.multiselect(
        "Promotion tier",
        promo_tiers,
        default=promo_tiers,
    )

    departments = ["All"] + sorted(data["DEPARTMENT"].dropna().unique().tolist())
    selected_department = st.selectbox("Department", departments)

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date = end_date = date_range

filtered = data[
    (data["CALENDAR_DATE"].dt.date >= start_date)
    & (data["CALENDAR_DATE"].dt.date <= end_date)
]

if selected_stores:
    filtered = filtered[filtered["STORE_ID"].isin(selected_stores)]

if selected_tiers:
    filtered = filtered[filtered["PROMO_TIER"].isin(selected_tiers)]

if selected_department != "All":
    filtered = filtered[filtered["DEPARTMENT"] == selected_department]

if filtered.empty:
    st.warning("No data matches the selected filters.")
    st.stop()

net_sales = filtered["NET_SALES_AMT"]
gross_sales = filtered["GROSS_SALES_AMT"]
discount = filtered["RETAIL_DISC_AMT"] + filtered["COUPON_DISC_AMT"]

total_net_sales = net_sales.sum()
total_units = filtered["UNITS_SOLD"].sum()
promo_rows = filtered["DISCOUNT_FLAG"].sum()
outlier_rows = filtered["IS_OUTLIER_DAY"].sum()
discount_pct = discount.sum() / gross_sales.sum() * 100 if gross_sales.sum() else 0

with st.container(horizontal=True):
    st.metric("Net sales", f"${total_net_sales:,.0f}", border=True)
    st.metric("Units sold", f"{total_units:,.0f}", border=True)
    st.metric("Promo flags", f"{promo_rows:,.0f}", border=True)
    st.metric("Outlier days", f"{outlier_rows:,.0f}", border=True)

st.markdown("### Sales trend")
daily_trend = (
    filtered.groupby("CALENDAR_DATE", as_index=False)
    .agg(Net_Sales=("NET_SALES_AMT", "sum"), Units_Sold=("UNITS_SOLD", "sum"))
    .sort_values("CALENDAR_DATE")
)
st.line_chart(
    daily_trend,
    x="CALENDAR_DATE",
    y="Net_Sales",
    x_label="Date",
    y_label="Net sales",
    alt="Daily net sales trend for the selected filters",
)

left, right = st.columns(2)

with left:
    st.markdown("### Net sales by promotion tier")
    tier_sales = (
        filtered.groupby("PROMO_TIER", as_index=False)
        .agg(Average_Net_Sales=("NET_SALES_AMT", "mean"))
        .sort_values("Average_Net_Sales", ascending=False)
    )
    st.bar_chart(
        tier_sales,
        x="PROMO_TIER",
        y="Average_Net_Sales",
        horizontal=True,
        alt="Average net sales by promotion tier",
    )

with right:
    st.markdown("### Sales by department")
    department_sales = (
        filtered.groupby("DEPARTMENT", as_index=False)
        .agg(Net_Sales=("NET_SALES_AMT", "sum"))
        .sort_values("Net_Sales", ascending=False)
        .head(10)
    )
    st.bar_chart(
        department_sales,
        x="DEPARTMENT",
        y="Net_Sales",
        horizontal=True,
        alt="Top departments by net sales",
    )

st.markdown("### Monthly sales trend")
monthly_trend = (
    filtered.assign(
        Month=filtered["CALENDAR_DATE"].dt.to_period("M").astype(str)
    )
    .groupby("Month", as_index=False)
    .agg(
        Net_Sales=("NET_SALES_AMT", "sum"),
        Gross_Sales=("GROSS_SALES_AMT", "sum"),
    )
    .sort_values("Month")
)
st.line_chart(
    monthly_trend,
    x="Month",
    y=["Net_Sales", "Gross_Sales"],
    x_label="Month",
    y_label="Sales",
    alt="Monthly net and gross sales trend",
)

store_col, product_col = st.columns(2)

with store_col:
    st.markdown("### Net sales by store")
    store_sales = (
        filtered.groupby("STORE_ID", as_index=False)
        .agg(Net_Sales=("NET_SALES_AMT", "sum"))
        .sort_values("Net_Sales", ascending=False)
    )
    store_sales["STORE"] = store_sales["STORE_ID"].astype(str)
    st.bar_chart(
        store_sales,
        x="STORE",
        y="Net_Sales",
        alt="Net sales comparison across stores",
    )

with product_col:
    st.markdown("### Top 10 products")
    product_sales = (
        filtered.groupby(
            ["PRODUCT_ID", "COMMODITY_DESC"],
            as_index=False,
        )
        .agg(Net_Sales=("NET_SALES_AMT", "sum"))
        .sort_values("Net_Sales", ascending=False)
        .head(10)
    )
    product_sales["PRODUCT"] = (
        product_sales["COMMODITY_DESC"].fillna("Unknown").str[:24]
    )
    st.bar_chart(
        product_sales,
        x="PRODUCT",
        y="Net_Sales",
        horizontal=True,
        alt="Top ten products by net sales",
    )

zero_col, outlier_col = st.columns(2)

with zero_col:
    st.markdown("### Zero-sales vs sales days")
    zero_sales = (
        filtered.assign(
            Sales_Status=filtered["IS_ZERO_SALE_DAY"].map(
                {1: "Zero Sales", 0: "Sales Recorded"}
            )
        )
        .groupby("Sales_Status", as_index=False)
        .size()
        .rename(columns={"size": "Records"})
    )
    st.bar_chart(
        zero_sales,
        x="Sales_Status",
        y="Records",
        color="Sales_Status",
        alt="Count of zero-sales and sales-recorded records",
    )

with outlier_col:
    st.markdown("### Outlier vs normal days")
    outlier_days = (
        filtered.assign(
            Day_Status=filtered["IS_OUTLIER_DAY"].map(
                {1: "Outlier", 0: "Normal"}
            )
        )
        .groupby("Day_Status", as_index=False)
        .size()
        .rename(columns={"size": "Records"})
    )
    st.bar_chart(
        outlier_days,
        x="Day_Status",
        y="Records",
        color="Day_Status",
        alt="Count of outlier and normal sales records",
    )

st.markdown("### Discount distribution")
discount_distribution = (
    filtered.assign(
        Discount_Band=pd.cut(
            filtered["DISCOUNT_PCT"],
            bins=[-0.01, 0, 15, 30, 50, 100, float("inf")],
            labels=[
                "0%",
                "0-15%",
                "15-30%",
                "30-50%",
                "50-100%",
                "100%+",
            ],
        )
    )
    .groupby("Discount_Band", as_index=False, observed=True)
    .size()
    .rename(columns={"size": "Records"})
)
st.bar_chart(
    discount_distribution,
    x="Discount_Band",
    y="Records",
    alt="Distribution of records by discount percentage band",
)

st.markdown("### Promo vs baseline")
comparison = (
    filtered.assign(
        Period=filtered["DISCOUNT_FLAG"].map({1: "Promotion", 0: "Baseline"})
    )
    .groupby("Period", as_index=False)
    .agg(
        Average_Net_Sales=("NET_SALES_AMT", "mean"),
        Gross_Sales=("GROSS_SALES_AMT", "sum"),
        Discount=("RETAIL_DISC_AMT", lambda s: s.sum()),
    )
)

st.dataframe(
    comparison,
    hide_index=True,
    column_config={
        "Average_Net_Sales": st.column_config.NumberColumn(
            "Average net sales", format="$%.2f"
        ),
        "Gross_Sales": st.column_config.NumberColumn("Gross sales", format="$%.2f"),
        "Discount": st.column_config.NumberColumn("Retail discount", format="$%.2f"),
    },
    alt="Promotion and baseline sales comparison",
)

st.info(
    f"The selected records contain a combined discount of **${discount.sum():,.2f}** "
    f"and an effective discount rate of **{discount_pct:.2f}%**."
)

table = filtered[
    [
        "CALENDAR_DATE",
        "STORE_ID",
        "PRODUCT_ID",
        "COMMODITY_DESC",
        "DEPARTMENT",
        "UNITS_SOLD",
        "NET_SALES_AMT",
        "DISCOUNT_PCT",
        "PROMO_TIER",
        "IS_OUTLIER_DAY",
    ]
].sort_values(["CALENDAR_DATE", "NET_SALES_AMT"], ascending=[False, False])

with st.expander("View filtered records"):
    st.dataframe(
        table,
        hide_index=True,
        column_config={
            "CALENDAR_DATE": st.column_config.DateColumn(
                "Date", format="YYYY-MM-DD"
            ),
            "UNITS_SOLD": st.column_config.NumberColumn(
                "Units sold", format="%.0f"
            ),
            "NET_SALES_AMT": st.column_config.NumberColumn(
                "Net sales", format="$%.2f"
            ),
            "DISCOUNT_PCT": st.column_config.NumberColumn(
                "Discount", format="%.2f%%"
            ),
        },
        alt="Filtered promotion sales records",
    )

    st.download_button(
        "Download filtered CSV",
        table.to_csv(index=False).encode("utf-8"),
        "promo_impact_filtered.csv",
        "text/csv",
        icon=":material/download:",
    )
