# Discount and Promotion Impact Analysis (Retail & E-Commerce)

Retail promotion analytics project using Python ETL, an Oracle star schema, and a Power BI dashboard. The analysis compares daily sales on promotional and non-promotional days; it is descriptive and does not by itself establish causal promotional impact.

## Project structure

* `raw_data/` - Locally downloaded source CSVs; ignored by Git.
* `clean_data/` - ETL outputs: fact sales and date, product, store, and campaign dimensions.
* `diagrams/star_schema_er_diagram.svg` - Current four-dimension star schema; the PNG is a legacy Power BI model screenshot.
* `docs/` - KPI methodology, data-quality report, and executive insights.
* `powerbi/Promo_Impact_Dashboard.pbix` - Power BI report.
* `python/etl_pipeline.py` - ETL and feature-generation pipeline.
* `python/validate_outputs.py` - Offline integrity checks for processed CSVs.
* `sql/01_ddl.sql` - Oracle table and index definitions.
* `sql/02_load_*.ctl` - SQL*Loader control files for dimensions and fact data.
* `sql/03_analysis_queries.sql`, `sql/04_views.sql` - Analysis queries and uplift view.

## Prerequisites

* Windows PowerShell and Python 3.15 (the version used to test this project).
* Internet access to install the pinned Python dependencies and download the source dataset.
* Power BI Desktop to open the report.
* An Oracle database and Oracle SQL*Loader to load and run the Oracle scripts. Oracle is not required for the Python ETL.

## Download the source dataset

Download **The Complete Journey** from the [official dunnhumby Source Files page](https://www.dunnhumby.com/source-files/), following the dataset provider's access and use terms. Extract the archive and copy these four files into the project's `raw_data/` directory, preserving the exact filenames:

* `transaction_data.csv`
* `product.csv`
* `campaign_desc.csv`
* `coupon.csv`

The other files in the archive are not used by this ETL. The source dataset is large and is not included in GitHub; `raw_data/` is intentionally ignored by Git. The processed outputs are included in `clean_data/`.

## Run the Python ETL (Windows PowerShell)

From the project directory:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe .\python\etl_pipeline.py
```

If source files are missing, the ETL reports their expected paths and exits without overwriting existing `clean_data` outputs. The script resolves input and output paths relative to itself, so it can be started from another working directory.

The source `DAY` field is sequential, not a verified calendar date. By default, the ETL labels day 1 as `2023-01-01` for reporting. To choose another reporting anchor, set it before running:

```powershell
$env:PROMO_ANALYTICS_START_DATE = "2024-01-01"
.\.venv\Scripts\python.exe .\python\etl_pipeline.py
```

## Validate the included processed data

The source data is not included, but the processed CSVs are. Validate their row counts, keys, foreign keys, and core flags without rerunning the ETL:

```powershell
.\.venv\Scripts\python.exe .\python\validate_outputs.py
```

## Power BI verification status

`powerbi/Promo_Impact_Dashboard.pbix` was opened in Power BI Desktop. All eight existing visuals were visible without a displayed rendering error: four KPI cards, a monthly sales line chart, a department comparison chart, a promo-tier chart, and a department slicer. This confirms only that the visuals rendered in that inspection; slicer interactions and post-change rendering have not been verified.

The included `clean_data/dim_store.csv` has four real `STORE_ID` values (`292`, `343`, `356`, `361`), with no null or duplicate keys; all fact rows match a store key. The file intentionally contains no other store attributes. However, the PBIX Data pane still lists only `dim_campaign`, `dim_date`, `dim_product`, and `fact_promo_sales`. `dim_store` has not been imported, its one-to-many relationship has not been created, and the existing relationships have not been fully verified. No PBIX changes were made or saved.

The inspected DAX measures define baseline and promo daily sales as averages of `NET_SALES_AMT` filtered respectively to `DISCOUNT_FLAG = 0` or `1`, and both exclude `IS_OUTLIER_DAY = 1`. Uplift is `(Promo Daily Sales - Baseline Daily Sales) / Baseline Daily Sales`. For the processed CSV with outlier days excluded, baseline is `0.184668`, promo sales is `2.675311`, uplift is `1348.7115%`, and promo revenue is `67,787.02`. The report displayed `0.18`, `2.68`, `1358.04%`, and `68K`; the uplift discrepancy remains unexplained, so no DAX calculation was changed.

The report's promo-tier chart displayed averages of `3.593516` (High Discount), `2.532745` (Standard Promo), `0.208333` (Overlapping Promo), and `0.200787` (No Promo). The CSV averages with outliers excluded are `3.417545`, `2.494179`, `0.232292`, and `0.184668`; averages including outliers are `3.591966`, `2.532468`, `0.232292`, and `0.201898`. Neither set exactly matches the report, so the chart discrepancy is also unresolved. The department slicer has not been tested; there is no separate promo-tier slicer among the existing eight visuals. Do not treat the Power BI model, KPI reconciliation, or interactions as fully verified.

## Oracle database

Run `sql/01_ddl.sql` to create the dimension and fact tables. From the project root, load dimensions before the fact table so its foreign keys resolve:

```powershell
$OracleUser = "YOUR_USER"
$OracleService = "YOUR_SERVICE"
sqlldr userid="$OracleUser@$OracleService" control=sql/02_load_dim_date.ctl
sqlldr userid="$OracleUser@$OracleService" control=sql/02_load_dim_product.ctl
sqlldr userid="$OracleUser@$OracleService" control=sql/02_load_dim_store.ctl
sqlldr userid="$OracleUser@$OracleService" control=sql/02_load_dim_campaign.ctl
sqlldr userid="$OracleUser@$OracleService" control=sql/02_load_data.ctl
```

SQL*Loader prompts for the database password when needed. Load into empty tables; these control files use `APPEND`, so rerunning them will create duplicate-key errors. Then run `sql/03_analysis_queries.sql` or create the view in `sql/04_views.sql`. `FACT_PROMO_SALES` references date, product, store, and campaign dimensions.

### SQL verification status

The four analysis statements in `sql/03_analysis_queries.sql` were executed against the included CSV data in an in-memory SQLite mirror. The view logic from `sql/04_views.sql` was also checked in SQLite after translating Oracle's `NVL` and `CREATE OR REPLACE VIEW` syntax. **These are not Oracle execution tests.** The DDL, SQL*Loader control files, and Oracle-specific syntax have not been run against an Oracle database.

## Analysis scope and interpretation

The pipeline selects stores `356`, `292`, `343`, and `361`, and the 50 highest-revenue products in those stores. It builds a 711-day product-store grid, flags zero-sales days, identifies campaign overlaps and outliers, and creates the star-schema CSV outputs.

Promo-versus-baseline averages are descriptive comparisons. The analysis does not match promo days to comparable control days or adjust for seasonality, availability, or other confounders, so uplift should not be interpreted as causal impact.
