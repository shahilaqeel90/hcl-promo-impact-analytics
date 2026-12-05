# Data Quality & ETL Audit Report

## 1. Source Dataset
* **Dataset:** Dunnhumby - *The Complete Journey* (Retail Transaction & Campaign Relational Tables)
* **Slice Scope:** 4 Stores (`356, 292, 343, 361`) x Top 50 Products across `711` continuous days.

## 2. ETL Transformation & Row-Count Reconciliation
| Pipeline Stage | Record Count | Notes / Quality Action |
| :--- | :---: | :--- |
| Raw `transaction_data.csv` | 2,595,732 | Full multi-store transaction log loaded |
| Filtered Store & Top-50 Product Txns | 17,133 | Sliced to target stores & top 50 SKUs |
| Complete Daily Star-Schema Fact Grid | 142,200 | Imputed missing product-store-day combinations |
| Promotional Records (`DISCOUNT_FLAG = 1`) | 25,539 | Active discount or campaign window |
| Baseline Records (`DISCOUNT_FLAG = 0`) | 116,661 | Non-promotional baseline observations |
| Zero-Sales Days (`IS_ZERO_SALE_DAY = 1`) | 128,042 | Explicitly flagged for accurate daily averages |
| Overlapping Promo Days (`>=2` Campaigns) | 48 | Flagged for multi-campaign cannibalization checks |
| Outlier Spike Days (`IS_OUTLIER_DAY = 1`) | 378 | Excluded from uplift aggregation views |

## 3. Data Hygiene Rules Applied
* Converted negative discount fields (`RETAIL_DISC`, `COUPON_DISC`, `COUPON_MATCH_DISC`) into absolute monetary values.
* Added a surrogate `CAMPAIGN_ID = 0` (`None`) record in `DIM_CAMPAIGN` to preserve referential integrity on non-campaign days.
* Added `DIM_STORE` for the four selected stores so the fact table can enforce store referential integrity.
* The counts above reflect the completed ETL run. Source CSVs are excluded from the repository; to reproduce the results, supply the four required files in `raw_data/`.
