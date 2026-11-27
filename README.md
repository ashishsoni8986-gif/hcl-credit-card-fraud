# Credit Card Fraud Pattern Analysis

End-to-end fraud analytics and rule-evaluation pipeline built using **Python**, **Oracle SQL**, and **Power BI** to detect anomalous credit card transactions, measure detection precision/recall, and analyze fraud patterns across drift phases.

## Key Dashboard Metrics
- **Total Transactions:** 120K
- **Labelled Fraud:** 11K
- **Flagged Transactions:** 17K
- **Rule Precision:** 34.25%
- **Rule Recall:** 50.05%
- **Fraud Amount Lost:** 515.48K

## Fraud Detection Rules
- **R1_Outlier**: Flags abnormal transaction amount spikes compared to baseline card spending.
- **R2_Midnight**: Flags high-risk activity occurring during the midnight window.
- **R3_Velocity**: Detects rapid consecutive card swipes using Oracle SQL window functions.
- **R4_Geo_ATO**: Identifies geographic mismatches and account-takeover indicators.

## Tech Stack & Architecture
1. **Data Preparation (`src/`)**: Python (`Pandas`) scripts for data cleaning, timestamp normalization, and drift-phase tagging.
2. **SQL Analytics & Star Schema (`sql/`)**: Oracle SQL queries for velocity feature extraction, multi-rule flagging, and star schema modeling (`cleaned_flagged_transactions` fact table + `dim_merchant` dimension).
3. **Interactive Dashboard (`dashboard/fraud_analysis.pbix`)**: 3-page Power BI report:
   - **Executive Overview**: Core KPI cards and daily flagged vs. labelled fraud trend.
   - **Rule & Pattern Analysis**: Rule-wise performance comparison and category drill-down (`merchant_category` -> `merchant_country` -> `fraud_type`).
   - **Flagged Transactions**: Interactive slicers (`merchant_category`, `is_midnight_window`, `triggered_rules`, `drift_phase_name`) paired with a transaction-level audit table.

## Project Structure
- `dashboard/fraud_analysis.pbix` — 3-page Power BI dashboard
- `docs/` — Problem statement, KPI definitions, insights summary, and Oracle/Schema screenshots
- `reports/` — Processed summary outputs
- `sql/` — Oracle SQL DDL, velocity queries, and views
- `src/` — Python data cleaning and feature scripts
- `README.md` — Project overview and setup guide

## How to Explore
1. Open `dashboard/fraud_analysis.pbix` in **Power BI Desktop** to interact with all three report pages.
2. Review `sql/` and `src/` for rule logic and preprocessing pipelines.
3. Check `docs/` for schema diagrams, query execution proofs, and analytical takeaways.
