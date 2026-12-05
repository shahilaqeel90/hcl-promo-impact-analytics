# Problem Statement, KPI Definitions & Methodology

## 1. Business Problem Statement
Retailers frequently run overlapping price markdowns and promotional campaigns without isolating true incremental demand from baseline sales, zero-sales days, and anomalous bulk-buying spikes. This project quantifies promotional uplift across 4 retail stores (`STORE_ID`: 356, 292, 343, 361) and the top 50 revenue-generating products over 711 days using a Star Schema data warehouse.

## 2. Core KPI Definitions
* **Gross Sales Amount:** `NET_SALES_AMT + ABS(RETAIL_DISC) + ABS(COUPON_DISC + COUPON_MATCH_DISC)`
* **Discount Percentage (`DISCOUNT_PCT`):** `((RETAIL_DISC_AMT + COUPON_DISC_AMT) / GROSS_SALES_AMT) * 100`
* **Discount Flag (`DISCOUNT_FLAG`):** Binary indicator (`1` if any retail/coupon discount > 0 or active campaign exists; `0` for non-promo baseline).
* **Baseline Daily Sales:** Mean daily `NET_SALES_AMT` during non-promotional days (`DISCOUNT_FLAG = 0`), excluding outlier days (`IS_OUTLIER_DAY = 0`).
* **Promo Daily Sales:** Mean daily `NET_SALES_AMT` during promotional days (`DISCOUNT_FLAG = 1`), excluding outlier days (`IS_OUTLIER_DAY = 0`).
* **Sales Uplift %:** `((Promo Daily Sales - Baseline Daily Sales) / Baseline Daily Sales) * 100`

These are descriptive comparisons, not causal estimates. Promo and baseline days are not matched or adjusted for seasonality, store effects, or product availability.

## 3. Edge-Case Handling Methodology
1. **Zero-Sales Days (`IS_ZERO_SALE_DAY`):** Constructed a complete `711 Days x 50 Products x 4 Stores` Cartesian grid (`142,200` rows) so days without transactions are explicitly recorded as `$0` rather than omitted.
2. **Overlapping Promotions (`IS_OVERLAPPING_PROMO`):** Expanded campaign start/end windows from `campaign_desc` and `coupon` tables; flagged days where `>= 2` campaigns ran simultaneously for the same product (`48` instances).
3. **Outlier Spike Filtering (`IS_OUTLIER_DAY`):** Applied product-level Interquartile Range (`Q3 + 3.0 * IQR`) on non-zero sales to isolate extreme bulk-purchase days (`378` rows) so baseline and uplift averages remain undistorted.

## 4. Calendar Date Assumption
The source `DAY` field is treated as a sequential day number. The ETL uses `2023-01-01` as a configurable reporting-calendar anchor by default; this is not verified as the source dataset's real calendar start date. Set `PROMO_ANALYTICS_START_DATE` before running the ETL if a different reporting anchor is required.
