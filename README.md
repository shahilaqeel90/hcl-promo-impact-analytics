# Discount and Promotion Impact Analysis (Retail & E-Commerce)

End-to-end retail analytics solution evaluating promotional effectiveness, baseline uplift, overlapping campaigns, zero-sales sparsity, and outlier spikes using **Python**, **Oracle SQL (Star Schema)**, and **Power BI**.

## Repository Structure
* `clean_data/` - Processed Star Schema CSVs (Fact & Dimensions)
* `diagrams/` - Star Schema ER Diagram (`star_schema_er_diagram.png`)
* `docs/` - KPI Methodology, Data Quality Report, Executive Insights
* `powerbi/` - Interactive Power BI Dashboard (`.pbix`)
* `python/` - ETL, grid imputation, campaign mapping & IQR outlier script
* `sql/` - Oracle DDL, SQL*Loader control file, queries & uplift views

## Key Deliverables
1. **Star Schema Data Warehouse (`sql/01_ddl.sql`):** `FACT_PROMO_SALES` linked to `DIM_DATE`, `DIM_PRODUCT`, and `DIM_CAMPAIGN`.
2. **Python ETL & Edge-Case Pipeline (`python/etl_pipeline.py`):** Handles negative discount normalization, zero-sales day grid expansion, overlapping campaign detection, and IQR outlier flagging.
3. **Oracle Analytical Views (`sql/03_analysis_queries.sql`, `sql/04_views.sql`):** Conditional aggregation comparing promo tiers and department-level uplift %.
4. **Power BI Dashboard (`powerbi/Promo_Impact_Dashboard.pbix`):** Executive KPIs, promo vs. baseline visuals, department slicers, and time-hierarchy drill-downs.
