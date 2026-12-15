# Discount and Promotion Impact Analysis (Retail & E-Commerce)

Retail promotion analytics project using Python ETL, an Oracle star schema, and a Power BI dashboard. The analysis compares daily sales on promotional and non-promotional days; it is descriptive and does not by itself establish causal promotional impact.

## Project structure

* `raw_data/` - Locally downloaded source CSVs; ignored by Git.
* `clean_data/` - ETL outputs: fact sales and date, product, store, and campaign dimensions.
* `diagrams/star_schema_er_diagram.svg` - Four-dimension star-schema diagram; the PNG is the current Power BI model view.
* `docs/` - KPI methodology, data-quality report, and executive insights.
* `powerbi/Promo_Impact_Dashboard2.pbix` - Power BI report.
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

## Run the Streamlit dashboard

From the project directory, install the pinned dependencies and launch the app:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run .\app.py
```

The app reads the processed CSV files from `clean_data/`. The `promo_impact_analysis.ipynb` notebook contains the same data joins with additional charts; open it in VS Code or Jupyter and run all cells.

## Power BI review status

The current report is `powerbi/Promo_Impact_Dashboard2.pbix`. Its model view contains `dim_campaign`, `dim_date`, `dim_product`, `dim_store`, and `fact_promo_sales`, with one-to-many relationships from all four dimensions to the fact table. The current model screenshot is `diagrams/star_schema_er_diagram.png`. The four `STORE_ID` values in `clean_data/dim_store.csv` are unique, and all fact rows resolve to a store key; the offline output validator passes.

The PBIX contains three report pages. Two still have the generic names `Page 1` and `Page 2`. The Executive Overview line chart uses `MONTH_NO` as its category, which combines the same month number across years; use a Year-Month field or date hierarchy before interpreting it as a time trend. A visible promo-tier chart also did not match the unfiltered CSV averages during this review. Its filters, slicer state, and measure results have not been reconciled, so do not treat the dashboard figures or interactions as fully verified.

The SVG diagram is aligned with the Oracle DDL and the four CSV dimensions. The Oracle fact table has a generated `FACT_ID` primary key; the CSV/Power BI fact table instead uses one row per `DAY_ID`, `PRODUCT_ID`, and `STORE_ID`.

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
