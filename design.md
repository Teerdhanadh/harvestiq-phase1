# HarvestIQ – Release 1.0 Design Document

**Project:** HarvestIQ Phase 1: Data Foundation and Market Analytics – Design Document  
**Client:** Braj Oil and General Mills Pvt. Ltd., Bharatpur  
**BRD Reference:** LV/DEL/BRD/2026-255  
**Release:** HarvestIQ Phase 1 (v1.0.0)  
**Phase:** Release 1.0 – Data Foundation and Procurement Analytics  
**Document Status:** Revised v1.3 – Ready for Final Client Approval  
**Prepared by:** HarvestIQ Engineering Team (LogicVeda Technologies)  
**Document Version:** 1.3  
**Project Timeline:** 21 Dec 2026 – 21 Jan 2027  
**Last Updated:** 27 December 2026  

---

# 1. Purpose and Scope

## 1.1 Purpose

The purpose of HarvestIQ Release 1.0 is to establish one reliable, validated, and traceable picture of Braj Oil and General Mills Pvt. Ltd.'s historical mustard seed procurement over the twelve-month period (December 2025 to November 2026) and compare it against actual regional APMC market conditions.

The primary business questions are:

1. **Is mill gate seed actually cheaper on a 42% oil-content basis than buying in the mandi?**
2. **How much volume did government MSP buying centres take away from the mill during MSP procurement weeks?**

The system will organize historical ledger records from `BOGM_sarson_Dec25_Nov26.zip`, validate every column, standardize quantities and rates, incorporate public daily market data for Bharatpur and Nadbai APMCs, and produce documented business measures.

The resulting platform will help the client understand:

- True effective purchase prices normalized to the standard **42% oil-content basis** (`oil_basis_price_per_qtl = rate_per_qtl / (1 + 0.02 * trunc(oil_pct_clean - 42))`; Rule 3) and **8% moisture weight deduction** (`net_weight_qtl = qty_qtl * (1 - max(0, floor(moisture_pct_clean - 8)) / 100)`; Rule 4), applied to every mustard purchase row in `fact_purchases` and every channel/market price comparison.
- Side-by-side weekly price and volume comparisons between **mill gate** and **mandi** (Bharatpur and Nadbai) procurement channels on a strict **42% oil-content basis** using the mill-gate arrival lab test results recorded in the same monthly files.
- Discrepancies between manual munim premium/deduction entries and the agreed 42% oil-basis and 8% moisture formulas.
- Weekly procurement volume shifts during **government MSP buying weeks** in Bharatpur district.
- Segregated tracking of **Taramira** purchases (Rule 6) and context-only summary visibility of non-purchase sales entries (`Tel bikri`, `Khal bikri`, `Sale`), kept strictly separate from purchase price analysis.
- Data completeness, accuracy, and reliability across all twelve monthly files.

## 1.2 Release 1.0 Objectives

The following objectives define the scope of this release (BRD Section 4 & Section 7):

1. Load and reconcile all twelve monthly client ledger files (December 2025 – November 2026, 4,468 raw rows) without manual edits (R1, R2).
2. Preserve original source records and maintain full row-level traceability (R2, Annexure A.3).
3. Validate every available column against documented rules on every pipeline run, halting with a clear error message if a hard check fails (R3).
4. Identify, isolate, and list exact duplicate records, test rows, and non-purchase rows with documented reasons (R2, R4).
5. Standardize quantity units (`Qtl`, `Bori`, `Kg`) to **quintals (`1 bori = 50 kg = 0.5 qtl`)** and purchase rates (`< 200` treated as per kg and multiplied by 100) to **per quintal** (R5, Rule 1, Rule 2).
6. Collect daily modal prices and arrivals for mustard at **Bharatpur** and **Nadbai** APMCs from Agmarknet / data.gov.in for December 2025 – November 2026 (R6).
7. Preserve public market data without manually editing source values, while logging exact source URLs, download timestamps, and missing market days (R7, Annexure A.2).
8. Develop documented SQL-based business measures computed in one central place (R9, R10, R12–R18).
9. Build a fast, mobile-friendly Streamlit dashboard for the MD, Purchase Director, Accountant, and Lab In-charge (R19, Section 10).
10. Prepare a findings report of no more than six pages with every finding traced to a table (R20).
11. Produce a separate data-quality note detailing every problem found, how it was handled, and how many rows it touched (R21).
12. Provide a reproducible Docker/Python environment and one-command rebuild process (Annexure A.1, A.3).

## 1.3 Scope Boundaries

### Included in Release 1.0

- Historical ledger data ingestion (`BOGM_sarson_Dec25_Nov26.zip` – 12 monthly files).
- Column-level data validation and automated cleaning rules.
- Duplicate, test-record, non-purchase (`Tel bikri`, `Khal bikri`, `Sale` — context only), and `Taramira` isolation.
- Quantity (`Qtl`) and rate (`INR/Qtl`) standardization.
- Universal **42% oil-basis normalization** (`oil_basis_price_per_qtl = rate_per_qtl / (1 + 0.02 * trunc(oil_pct_clean - 42))`, with `"nt"` rows settled at `42%` and flagged, and mandi arrival lab test results from the same monthly files applied directly) and **8% moisture weight-adjustment** calculations with full-point truncation on both oil and moisture.
- Bharatpur and Nadbai APMC daily market-data integration.
- Documented SQL analytical data model and measures.
- Streamlit dashboard (`< 5s` load time on ordinary laptop, mobile responsive).
- Findings report (`<= 6` pages) and Data Quality Note.
- Automated CI validation and one-command rebuild.

### Excluded from Release 1.0

- **Oil and cake yield calculations:** Excluded (tracked separately in mill production records; BRD Section 5.2).
- **Selling prices of oil (`Tel bikri`) and oil cake (`Khal bikri`):** Strictly excluded from all purchase price and procurement analyses; retained as **context-only** summary figures per client instruction (DEC-04).
- **Forecasting prices or arrivals:** Deferred to **Release 2.0** (internship month 2) using scikit-learn, statsmodels, LightGBM, and MLflow per client agreement to establish one true picture of the past year first (BRD Section 5.2 & Annexure A.1).

---

# 2. Data Flow

## 2.1 High-Level Data Flow

- **Input files:** Twelve monthly client ledger exports from `BOGM_sarson_Dec25_Nov26.zip` (4,468 raw rows covering December 2025 to November 2026) and public daily modal prices and arrivals for mustard at Bharatpur and Nadbai APMCs sourced from Agmarknet / data.gov.in.
- **Cleaning steps:** Automated Python/DuckDB scripts inventory and hash raw files without manual edits, parse mixed `TXN_DATE` formats, anonymize farmer PII (`PARTY_NAME`, `MOBILE`) into deterministic `farmer_code` IDs, separate non-purchase sales rows (`Tel bikri`, `Khal bikri`, `Sale`) for context-only reporting and segregate `Taramira` records, isolate exact duplicates and test rows with logged reasons, standardize quantities to quintals (`1 bori = 50 kg`), normalize rates (`< 200` treated as per kg and converted to per quintal), clean `%` strings in `OIL_PCT` and `MOISTURE`, assign `"nt"` (not tested) oil rows to the **42% baseline and flag them**, apply the mill-gate arrival lab results recorded in the same files to all mandi lots, and compute `oil_basis_price_per_qtl` on every mustard purchase lot using full-point truncation on both oil and moisture.
- **Output tables:** Clean Parquet/DuckDB analytical tables (`fact_purchases`, `fact_taramira_purchases`, `dim_farmers`, `dim_buy_points`, `fact_lab_results`, `dim_calendar`, and `fact_public_prices`) alongside `audit_quarantine_rows` and reconciliation logs feeding the Streamlit dashboard, data quality note, and findings report.

## 2.2 Data Pipeline Architecture

The proposed pipeline follows eight deterministic stages:

**Stage 1 – Source Data Collection**

Collect the twelve monthly ledger exports from `BOGM_sarson_Dec25_Nov26.zip` and download public daily wholesale prices and arrivals for mustard at Bharatpur and Nadbai APMCs from Agmarknet / data.gov.in. Register every file in `source_file_registry` with SHA-256 file hashes before processing.

**Stage 2 – Raw Data Ingestion**

Load all 4,468 source records into `raw_transactions` exactly as received. Raw files stay outside Git version control (Annexure A.4) and are never modified or overwritten during cleaning.

**Stage 3 – Data Validation**

Execute `pandera` schema and domain checks across every column on every run (R3):

- Column presence and schema alignment across all 12 monthly files.
- Mixed `TXN_DATE` format parsing (`7-Apr-26`, `2026-04-17`, `28-04-2026`).
- `TYPE` classification (`Kharid`, `Purchase`, `PUR` vs. `Tel bikri`, `Khal bikri`, `Sale`).
- `VARIETY` classification (`Sarson`, `Mustard`, `Rai`, `SARSO` vs. `Taramira`, `Tara`).
- Numeric bounds on `QTY`, `RATE`, `OIL_PCT`, and `MOISTURE`.
- Exact duplicate and test-row identification.

**Stage 4 – Data Cleaning, Anonymization, and Standardization**

Apply documented transformations in code (Annexure A.3):

- Replace `PARTY_NAME` and `MOBILE` with deterministic `farmer_code` hashes so zero PII enters clean tables, logs, or reports (R11, Annexure A.4).
- Convert `QTY` using `UNIT` (`Qtl`, `Bori`, `Kg`) into `qty_qtl` (`1 bori = 50 kg = 0.5 qtl`; Rule 1).
- Normalize `RATE` into `rate_per_qtl` (`RATE < 200` multiplied by `100`; Rule 2).
- Strip `%` symbols and standardize `OIL_PCT`—assigning `"nt"` (and blank) rows to **`42.0%` baseline and flagging them** (`oil_status = 'NOT_TESTED'`, `is_nt_oil_defaulted = TRUE`)—and using the mill-gate arrival lab test results recorded in the same monthly files for all mandi lots (DEC-02, DEC-03).
- Route non-purchase sales rows (`Tel bikri`, `Khal bikri`, `Sale` — context only), exact duplicates, test rows, and invalid rows into `audit_quarantine_rows` with explicit disposition reasons (R2, R4, DEC-04).
- Segregate `Taramira` lots into `fact_taramira_purchases` (Rule 6).

**Stage 5 – Market Data Integration**

Import daily Bharatpur and Nadbai APMC mustard modal prices and arrivals into `fact_public_prices`. Preserve original government figures without manual edits, record source URLs and download timestamps, verify per-quintal price units (R8), and log market holidays/missing dates explicitly without silent interpolation (R7, Annexure A.2).

**Stage 6 – Analytical Data Modelling**

Build the documented SQL star-schema tables and analytical views in DuckDB over Parquet (`fact_purchases`, `dim_farmers`, `dim_buy_points`, `fact_lab_results`, `dim_calendar`, `fact_public_prices`), computing `oil_basis_price_per_qtl = rate_per_qtl / (1 + 0.02 * trunc(oil_pct_clean - 42))` on every mustard purchase row in `fact_purchases` (Rule 3, DEC-01), applying 8% moisture weight adjustment with full-point truncation on both oil and moisture (Rule 4, DEC-06), and tagging official Bharatpur district MSP buying weeks (Rule 5).

**Stage 7 – Reporting and Visualization**

Serve pre-aggregated analytical outputs to the Streamlit dashboard (R19) and export reconciled tables for the 6-page Findings Report (R20) and Data Quality Note (R21).

**Stage 8 – Quality Assurance and Delivery**

Run automated reconciliation checks (ensuring all 4,468 rows are accounted for), PII leakage scans, and idempotency tests before releasing deliverables.

---

# 3. Proposed Technology Architecture

The technology stack strictly complies with LogicVeda Annexure A.1 non-negotiable standards:

| Component | Technology | Purpose |
| :--- | :--- | :--- |
| Programming language | Python 3.11+ | Core ingestion, cleaning, validation, and pipeline orchestration |
| Analytical database | DuckDB | Documented SQL transformations, star-schema modelling, and fast aggregations |
| Storage format | Parquet | Columnar storage for clean, quarantined, and analytical tables |
| Data processing | Polars or pandas | Ledger parsing, date normalization, and PII hashing |
| Data validation | Pandera or Great Expectations | Schema and rule enforcement on every pipeline run and PR |
| Dashboard | Streamlit | Interactive, mobile-responsive dashboard (`< 5s` load time) |
| Environment | Docker | Reproducible one-command rebuild on a clean machine |
| Version control | GitHub | Single repository with reviewed pull requests and decision log |
| CI/CD | GitHub Actions | Automated unit, validation, measure, and idempotency tests on every PR |

*(Note: Forecasting libraries—scikit-learn, statsmodels, LightGBM, MLflow—are intentionally omitted in Release 1.0 and reserved for Release 2.0 per Annexure A.1.)*

## 3.1 Architectural Principles

1. **Traceability:** Every analytical figure in the dashboard and 6-page findings report traces directly to documented SQL tables and source `TXN_NO` / file row numbers.
2. **Reproducibility:** A single CLI command rebuilds all tables, checks, and outputs from raw files as received without manual intervention (Annexure A.3).
3. **Data Preservation:** Raw ledger files and downloaded Agmarknet CSVs are never edited by hand; all corrections are versioned code rules with logged reasons.
4. **Validation First:** Hard schema and domain checks execute before analytical calculations; any failed check halts the run with a clear diagnostic message (R3).
5. **Privacy by Design:** Farmer names and phone numbers are stripped and converted to surrogate `farmer_code` identifiers during ingestion and never appear in outputs, logs, or screenshots (R11, Annexure A.4).
6. **Single Definition of Truth:** Every business measure is defined once in documented SQL and reused across all views and reports (R10).

---

# 4. Proposed Data Model and Tables

The data model separates file auditing, quarantined exceptions, dimension tables, procurement facts, lab facts, and public APMC market data.

## 4.1 Source File Registry – `source_file_registry`

**Purpose:** Maintain an inventory of all twelve monthly ledger files and public market downloads to verify completeness and detect file changes.

| Column | Type | Description |
| :--- | :--- | :--- |
| `file_id` | VARCHAR | Unique identifier for the source file |
| `file_name` | VARCHAR | Original filename inside `BOGM_sarson_Dec25_Nov26.zip` or market download |
| `file_type` | VARCHAR | `CLIENT_LEDGER` or `PUBLIC_MARKET_DATA` |
| `reporting_period` | VARCHAR | Month/year covered (`2025-12` to `2026-11`) |
| `source_name` | VARCHAR | `Braj Oil Ledger` or `Agmarknet / data.gov.in` |
| `source_url` | VARCHAR | Exact download URL for public market datasets (R7) |
| `downloaded_at` | TIMESTAMP | Timestamp when file was received or downloaded (R7) |
| `file_hash` | VARCHAR | SHA-256 checksum for reproducibility verification |
| `raw_row_count` | INTEGER | Total rows read from file (sums to 4,468 across 12 client files) |
| `processing_status` | VARCHAR | `PROCESSED` or `FAILED` |

## 4.2 Raw Ledger Staging – `raw_transactions` (Local/Private Runtime Only)

**Purpose:** Hold unaltered ledger rows in memory/local staging during pipeline execution before PII removal. Excluded from Git and shared outputs.

| Column | Description |
| :--- | :--- |
| `file_id` | Foreign key to `source_file_registry` |
| `source_row_number` | 1-based row index in the monthly ledger file |
| `TXN_NO` | Original transaction/voucher number (e.g., `BR11908`) |
| `TXN_DATE` | Raw date string in mixed formats (`7-Apr-26`, `2026-04-17`, etc.) |
| `TYPE` | Raw transaction kind (`Kharid`, `Purchase`, `PUR`, `Tel bikri`, `Khal bikri`, `Sale`) |
| `PARTY_NAME` | Raw farmer/buyer name (hashed immediately to `farmer_code`, never persisted downstream) |
| `MOBILE` | Raw phone number (hashed/dropped immediately, never persisted downstream) |
| `VARIETY` | Raw seed variety (`Sarson`, `Mustard`, `Rai`, `SARSO`, `Taramira`, `Tara`) |
| `GRADE` | Raw oil band (`42%`, `Std`, `43`, `High oil`, `40`, `Low oil`) |
| `QTY` | Raw numeric quantity |
| `UNIT` | Raw unit (`Qtl`, `Bori`, `Kg`) |
| `RATE` | Raw rate (per quintal or per kg) |
| `OIL_PCT` | Raw lab oil content (`42`, `41%`, `"nt"`, blank) |
| `MOISTURE` | Raw moisture content (`6`, `8%`, blank) |

## 4.3 Clean Mustard Purchases Fact – `fact_purchases`

**Purpose:** Store validated, standardized mustard seed (`Sarson` / `Rai` / `Mustard`) procurement transactions for analytical processing (R9). Every purchase lot in `fact_purchases` carries its standardized 42% oil-basis price (`oil_basis_price_per_qtl`).

| Column | Type | Description |
| :--- | :--- | :--- |
| `txn_no` | VARCHAR | Primary key; validated transaction identifier (`TXN_NO`) |
| `source_file_id` | VARCHAR | Reference to `source_file_registry` |
| `source_row_number` | INTEGER | Original row position in monthly ledger |
| `txn_date` | DATE | Standardized ISO date (`2025-12-01` to `2026-11-30`) |
| `farmer_code` | VARCHAR | Anonymized surrogate farmer code (zero PII; R11) |
| `buy_point_id` | VARCHAR | Foreign key to `dim_buy_points` (`GATE`, `MANDI_BHARATPUR`, `MANDI_NADBAI`) |
| `variety_clean` | VARCHAR | Standardized mustard variety (`SARSON`, `RAI`, `MUSTARD`) |
| `raw_qty` | DOUBLE | Original quantity preserved for audit |
| `raw_unit` | VARCHAR | Original unit (`Qtl`, `Bori`, `Kg`) |
| `qty_qtl` | DOUBLE | Standardized gross quantity in quintals (`1 bori = 0.5 qtl`; Rule 1) |
| `net_weight_qtl` | DOUBLE | Moisture-adjusted payable weight: `qty_qtl * (1 - max(0, floor(moisture_pct_clean - 8)) / 100)` (Rule 4) |
| `raw_rate` | DOUBLE | Original recorded rate preserved for audit |
| `rate_per_qtl` | DOUBLE | Standardized rate per quintal (`RATE < 200` multiplied by 100; Rule 2) |
| `oil_pct_clean` | DOUBLE | Standardized lab oil % (`42.0` when `"nt"` or blank per DEC-02; arrival lab test used for mandi lots per DEC-03) |
| `oil_points_from_42` | INTEGER | Full percentage points from 42%: `trunc(oil_pct_clean - 42)` (Rule 3, DEC-06) |
| `oil_adjustment_factor` | DOUBLE | Multiplier: `1 + (0.02 * oil_points_from_42)` (Rule 3, DEC-01) |
| `oil_basis_price_per_qtl` | DOUBLE | Effective 42% oil-basis purchase price: `rate_per_qtl / oil_adjustment_factor` (Rule 3, DEC-01) |
| `is_nt_oil_defaulted` | BOOLEAN | `TRUE` when `OIL_PCT` was `"nt"` or blank and assigned `42%` baseline (DEC-02) |
| `recorded_amount` | DOUBLE | Ledger settlement amount (if present in source columns) |
| `expected_rule3_amount` | DOUBLE | Recomputed settlement amount under Rule 3 & Rule 4 for audit (R17) |
| `payment_date` | DATE | Settlement/payment date (if present in source columns for R15) |
| `correction_applied` | VARCHAR | Explicit description of any rule-based normalization applied (R2) |

## 4.4 Segregated Taramira Purchases Fact – `fact_taramira_purchases`

**Purpose:** Store validated `Taramira` (`Taramira`, `Tara`) purchase transactions separately from mustard seed per **Business Rule 6** so Taramira pricing and oil percentages do not distort Sarson benchmarks.

| Column | Type | Description |
| :--- | :--- | :--- |
| `txn_no` | VARCHAR | Primary key; validated transaction identifier |
| `source_file_id` | VARCHAR | Reference to `source_file_registry` |
| `source_row_number` | INTEGER | Original row position |
| `txn_date` | DATE | Standardized ISO date |
| `farmer_code` | VARCHAR | Anonymized surrogate farmer code |
| `buy_point_id` | VARCHAR | Procurement channel identifier |
| `variety_clean` | VARCHAR | `TARAMIRA` |
| `qty_qtl` | DOUBLE | Standardized quantity in quintals |
| `rate_per_qtl` | DOUBLE | Standardized rate per quintal |
| `oil_pct_clean` | DOUBLE | Cleaned lab oil percentage (where tested) |
| `moisture_pct_clean` | DOUBLE | Cleaned moisture percentage |

## 4.5 Quarantined & Non-Purchase Records – `audit_quarantine_rows`

**Purpose:** Account for every row from the 4,468 raw records that is not a valid mustard/taramira purchase, ensuring 100% row reconciliation (R2, R4). Non-purchase sales (`Tel bikri`, `Khal bikri`, `Sale`) are kept strictly out of purchase price analysis and summarized for **context only** (DEC-04).

| Column | Type | Description |
| :--- | :--- | :--- |
| `quarantine_id` | VARCHAR | Unique audit identifier |
| `source_file_id` | VARCHAR | Reference to `source_file_registry` |
| `source_row_number` | INTEGER | Original row number |
| `txn_no` | VARCHAR | Original `TXN_NO` (if present) |
| `raw_type` | VARCHAR | Original `TYPE` value (`Tel bikri`, `Khal bikri`, `Sale`, etc.) |
| `disposition` | VARCHAR | `NON_PURCHASE_SALE`, `EXACT_DUPLICATE`, `TEST_ROW`, `INVALID_RECORD` |
| `reason` | VARCHAR | Specific rule or validation failure explaining why the row was set aside |

## 4.6 Farmer Dimension – `dim_farmers`

**Purpose:** Provide anonymized farmer references (`farmer_code` only) and village-level grouping for next season's oil-content analysis (R9, R11, R18).

| Column | Type | Description |
| :--- | :--- | :--- |
| `farmer_code` | VARCHAR | Primary key; deterministic non-reversible hash ID |
| `village_code` | VARCHAR | Anonymized/standardized village label (if available in ledger for R18) |
| `first_txn_date` | DATE | Earliest recorded transaction date in the period |
| `total_lots_count` | INTEGER | Count of valid purchase lots |

## 4.7 Buy Point Dimension – `dim_buy_points`

**Purpose:** Distinguish Mill Gate procurement from Bharatpur and Nadbai mandi purchases (R9, R13). Mandi lots were tested on arrival at the mill and use their actual lab results from the same monthly files (DEC-03).

| Column | Type | Description |
| :--- | :--- | :--- |
| `buy_point_id` | VARCHAR | Primary key (`GATE`, `MANDI_BHARATPUR`, `MANDI_NADBAI`, `MANDI_OTHER`) |
| `channel_type` | VARCHAR | `GATE` or `MANDI` |
| `market_name` | VARCHAR | `Mill Gate`, `Bharatpur APMC`, `Nadbai APMC` |

## 4.8 Lab Results Fact – `fact_lab_results`

**Purpose:** Store standardized oil content and moisture measurements per purchase lot (for both mill gate and mandi lots tested on arrival; DEC-03), flag `"nt"` rows defaulted to `42%` (DEC-02), record full-point truncations on both oil and moisture (DEC-06), and flag Rule 3 audit variances (R9, R16, R17).

| Column | Type | Description |
| :--- | :--- | :--- |
| `txn_no` | VARCHAR | Primary key & foreign key to `fact_purchases` / `fact_taramira_purchases` |
| `oil_pct_raw` | VARCHAR | Raw `OIL_PCT` string (`42`, `41%`, `42.5`, `"nt"`, blank) |
| `oil_pct_clean` | DOUBLE | Standardized numeric oil percentage (`42.0` when `"nt"` or blank per DEC-02) |
| `oil_status` | VARCHAR | `TESTED` or `NOT_TESTED` (`"nt"` / blank flagged per DEC-02) |
| `moisture_pct_raw` | VARCHAR | Raw `MOISTURE` string (`6`, `6.5`, `8%`, blank) |
| `moisture_pct_clean` | DOUBLE | Standardized numeric moisture percentage |
| `moisture_points_above_8` | INTEGER | Full percentage points above 8%: `max(0, floor(moisture_pct_clean - 8))` (DEC-06) |
| `grade_clean` | VARCHAR | Standardized oil grade (`HIGH_OIL`, `STANDARD_42`, `LOW_OIL`, `UNSPECIFIED`) |
| `rule3_variance_flag` | BOOLEAN | `TRUE` if ledger premium/deduction differs from Rule 3 calculation (R17) |
| `rule3_variance_inr` | DOUBLE | Rupee difference between ledger amount and expected Rule 3 amount |

## 4.9 Calendar Dimension – `dim_calendar`

**Purpose:** Support weekly aggregations and mark official government MSP procurement weeks in Bharatpur district (R9, R14, Rule 5).

| Column | Type | Description |
| :--- | :--- | :--- |
| `cal_date` | DATE | Primary key (`2025-12-01` through `2026-11-30`) |
| `year_month` | VARCHAR | `YYYY-MM` |
| `iso_week` | VARCHAR | `YYYY-Www` |
| `week_start_date` | DATE | Monday start date of the procurement week |
| `is_msp_buying_week` | BOOLEAN | `TRUE` when government MSP centres in Bharatpur district were open (Rule 5) |
| `msp_source_ref` | VARCHAR | Official government notification / source URL documenting MSP dates |

## 4.10 Daily Public Market Prices Fact – `fact_public_prices`

**Purpose:** Store daily wholesale modal prices and arrivals for mustard at Bharatpur and Nadbai APMCs from Agmarknet / data.gov.in (R6, R7, R8, R9).

| Column | Type | Description |
| :--- | :--- | :--- |
| `market_date` | DATE | Composite primary key; date of market observation |
| `market_name` | VARCHAR | Composite primary key; `Bharatpur` or `Nadbai` |
| `commodity` | VARCHAR | `Mustard` |
| `variety` | VARCHAR | Reported Agmarknet variety |
| `min_price_per_qtl` | DOUBLE | Minimum reported price (`INR/Qtl`) |
| `max_price_per_qtl` | DOUBLE | Maximum reported price (`INR/Qtl`) |
| `modal_price_per_qtl` | DOUBLE | Modal price (`INR/Qtl`) used as comparison benchmark (R8, R12) |
| `arrivals_qtl` | DOUBLE | Reported market arrivals converted to quintals |
| `is_market_missing` | BOOLEAN | `TRUE` for dates with no Agmarknet report (holidays/gaps logged, never interpolated) |
| `source_url` | VARCHAR | Exact Agmarknet / data.gov.in endpoint or dataset reference (R7) |
| `download_timestamp` | TIMESTAMP | Exact download timestamp (R7) |

## 4.11 Analytical Output Views / Tables

Built from documented SQL over the core tables above:

- **`agg_paid_vs_market_daily_weekly`:** Compares daily and weekly volume-weighted `oil_basis_price_per_qtl` against `Bharatpur` and `Nadbai` modal prices on the 42% oil basis (R12, DEC-01).
- **`agg_gate_vs_mandi_weekly`:** Compares weekly volume (`qty_qtl`) and `oil_basis_price_per_qtl` between `GATE` and `MANDI` channels strictly on the 42% oil basis using mill-arrival lab tests for mandi lots (R13, DEC-01, DEC-03).
- **`agg_msp_volume_weekly`:** Tracks weekly purchased quintals overlaid with `is_msp_buying_week` flags to quantify MSP volume diversion (R14).
- **`audit_rule3_discrepancies`:** Lists every transaction where manual munim premiums/deductions differ from the Rule 3 formula for Accountant review (R17).

---

# 5. Relationships Between Tables

- `source_file_registry` (1) → (*) `fact_purchases`, `fact_taramira_purchases`, `audit_quarantine_rows`: Every loaded or quarantined row traces back to its exact source file and row number.
- `dim_farmers` (1) → (*) `fact_purchases`, `fact_taramira_purchases`: Connects transactions to anonymized `farmer_code` records.
- `dim_buy_points` (1) → (*) `fact_purchases`: Segments procurement into Mill Gate vs. Bharatpur/Nadbai Mandis.
- `fact_purchases` (1) → (1) `fact_lab_results`: Links every mustard lot to its oil content, moisture test, `"nt"` flag, and Rule 3 variance check.
- `dim_calendar` (1) → (*) `fact_purchases`, `fact_public_prices`: Aligns client transactions and APMC prices by date and ISO week, attaching `is_msp_buying_week` flags.
- `fact_public_prices` (*) → (*) `agg_paid_vs_market_daily_weekly`: Joins Bharatpur and Nadbai modal prices to client transactions on matching `txn_date` / `iso_week`.

---

# 6. Business Measures and Calculation Definitions

Every measure is defined once in documented SQL (R10) and verified against hand calculations (Acceptance Criterion #3).

## 6.1 Standardized Quantity (`qty_qtl`) – Business Rule 1 & R5

All quantities are converted to **quintals (`1 Qtl = 100 kg`)**:

- If `UNIT` is `Qtl` → `qty_qtl = QTY`
- If `UNIT` is `Bori` → `qty_qtl = QTY * 0.50` *(since 1 bori = 50 kg)*
- If `UNIT` is `Kg` → `qty_qtl = QTY / 100.0`

## 6.2 Standardized Purchase Rate (`rate_per_qtl`) – Business Rule 2 & Acceptance #2

All rates are normalized to **Rupees per quintal (`INR/Qtl`)**:

- If `RATE < 200` → `rate_per_qtl = RATE * 100.0` *(recorded per kg, e.g., `58.55` → `5,855.00 INR/Qtl`)*
- If `RATE >= 200` → `rate_per_qtl = RATE` *(already recorded per quintal, e.g., `5,870.00 INR/Qtl`)*

## 6.3 Moisture Weight Deduction (`net_weight_qtl`) – Business Rule 4 & DEC-06

- Base moisture threshold is **8%**.
- Per Rule 4 ("each full percentage point above 8%"), half-point moisture readings (such as `6.5%` or `8.5%`) are truncated (`floor`) to full percentage points (DEC-06).
- For `moisture_pct_clean > 8.0`, deduct **1% of weight** for each full percentage point above 8%:
  \[\text{Moisture Deduction \%} = \max\left(0,\ \lfloor \text{moisture\_pct\_clean} - 8 \rfloor\right)\]
  \[\text{net\_weight\_qtl} = \text{qty\_qtl} \times \left(1 - \frac{\text{Moisture Deduction \%}}{100}\right)\]

## 6.4 42% Oil-Basis Purchase Price (`oil_basis_price_per_qtl`) – Business Rule 3, R12 & DEC-01–03, DEC-06

Every mustard purchase lot in `fact_purchases` is normalized to the **42% standard oil content basis** so that every price comparison (including mandi lots versus mill gate purchases and comparisons against Bharatpur/Nadbai APMC modal prices) uses the exact same 42% oil-basis price (DEC-01):

- Per Rule 3 ("each full percentage point above or below 42%"), half-point oil readings (such as `40.5%` or `42.5%`) are truncated (`trunc`) to full percentage points (DEC-06):
  \[\text{Oil Points Diff} = \text{trunc}(\text{oil\_pct\_clean} - 42)\]
- Each full percentage point above or below `42%` adjusts the price by **± 2%**:
  \[\text{Oil Adjustment Factor} = 1 + (0.02 \times \text{Oil Points Diff})\]
  \[\text{oil\_basis\_price\_per\_qtl} = \frac{\text{rate\_per\_qtl}}{\text{Oil Adjustment Factor}}\]
- **`"nt"` (Not Tested) Handling (DEC-02):** Rows where `OIL_PCT` is `"nt"` (or blank) are assigned `oil_pct_clean = 42.0` (`Oil Points Diff = 0`, `Oil Adjustment Factor = 1.00`, so `oil_basis_price_per_qtl = rate_per_qtl`) and flagged with `is_nt_oil_defaulted = TRUE` and `oil_status = 'NOT_TESTED'`.
- **Mandi Lots Lab Results (DEC-03):** Mandi lots were tested on arrival at the mill, and those arrival lab results from the same monthly files are used directly in the formula above (never treated as untested).
- *Worked Example (Verification for Acceptance #3):* If a lot with `41%` oil (`-1` full point below 42%) is bought at `5,855 INR/Qtl`, the adjustment factor is `1 + 0.02 * (-1) = 0.98`, giving an equivalent 42%-oil basis purchase price of `5,855 / 0.98 = 5,974.49 INR/Qtl`. If a lot has `42.5%` oil, `trunc(42.5 - 42) = 0`, so `Oil Adjustment Factor = 1.00` and `oil_basis_price_per_qtl = rate_per_qtl`.

## 6.5 Paid vs. Market Price Spread (`spread_vs_bharatpur_qtl`) – R12 & DEC-01

\[\text{spread\_vs\_bharatpur\_qtl} = \text{Volume-Weighted Avg } (\text{oil\_basis\_price\_per\_qtl}) - \text{Bharatpur Modal Price per Qtl}\]

- Computed daily and weekly on matching dates where Bharatpur APMC market data exists, strictly using `oil_basis_price_per_qtl` from `fact_purchases`.
- A **negative** spread confirms the mill procured equivalent 42%-oil seed cheaper than the Bharatpur mandi modal price.

## 6.6 Weekly Gate vs. Mandi Comparison – R13, DEC-01 & DEC-03

- Aggregates `qty_qtl` (total volume) and volume-weighted average `oil_basis_price_per_qtl` (using mill-gate arrival lab results for mandi lots) by `iso_week` and `channel_type` (`GATE` vs. `MANDI`) so every channel comparison is on the **42% oil basis**.

## 6.7 Weekly Procurement Volume & MSP Impact – R14 & Rule 5

- Total `qty_qtl` purchased per `iso_week` segmented by `is_msp_buying_week` (`TRUE` vs. `FALSE`), comparing average weekly intake during open government MSP procurement weeks in Bharatpur district against non-MSP weeks.

## 6.8 Rule 3 Premium/Deduction Variance (`rule3_variance_inr`) – R17

- Compares actual recorded ledger settlement values against expected Rule 3 + Rule 4 calculations and flags every row with a variance exceeding `INR 1.00` for Accountant review.

## 6.9 Should-Have Measures (Priority S – Built After Must-Haves)

- **Days to Pay Farmers (`days_to_pay` – R15):** `payment_date - txn_date` (where payment dates are available in the ledger).
- **Average Oil Content by Village (`avg_oil_by_village` – R18):** Volume-weighted average `oil_pct_clean` grouped by anonymized `village_code` to guide next season's procurement.

---

# 7. Data Quality, Validation Checks & Project Risks

Automated validation rules (`pandera` + SQL assertions) execute on every pipeline run. Per **R3**, any failed hard validation check halts execution immediately with a clear error message.

## 7.1 File-Level & Reconciliation Checks (R1, R2, Acceptance #1)

- Confirm all 12 monthly files from `BOGM_sarson_Dec25_Nov26.zip` are present and readable without manual modification.
- Compute SHA-256 hashes and row counts per file.
- **Hard Reconciliation Assertion:**
  \[\text{Raw Rows (4,468)} == \text{Count}(\text{fact\_purchases}) + \text{Count}(\text{fact\_taramira\_purchases}) + \text{Count}(\text{audit\_quarantine\_rows})\]
  Must hold both per monthly file and across the full 12-month dataset.

## 7.2 Column Schema & Format Validation (R3, Section 8)

- **`TXN_DATE`:** Parse multiple observed formats (`%d-%b-%y`, `%Y-%m-%d`, `%d-%m-%Y`); reject unparseable or out-of-range dates (`< 2025-12-01` or `> 2026-11-30`).
- **`TYPE`:** Map `Kharid`, `Purchase`, `PUR` to purchases; route `Tel bikri`, `Khal bikri`, `Sale` to `audit_quarantine_rows` as `NON_PURCHASE_SALE` (excluded from purchase price analysis; context only per DEC-04).
- **`VARIETY`:** Map `Sarson`, `Mustard`, `Rai`, `SARSO` to `fact_purchases`; route `Taramira`, `Tara` to `fact_taramira_purchases` (Rule 6).
- **`QTY` & `UNIT`:** Verify `QTY > 0` and `UNIT IN ('Qtl', 'Bori', 'Kg')`.
- **`RATE`:** Verify `RATE > 0` and post-conversion `rate_per_qtl >= 200` within plausible market bounds (`2,000 – 15,000 INR/Qtl`).
- **`OIL_PCT`:** Strip `%`, parse numeric values within plausible physical bounds (`25.0% – 55.0%`), and assign `"nt"` / blank rows to `42.0%` while flagging them (`NOT_TESTED`; DEC-02). Verify mandi lots use their mill-arrival lab test results recorded in the same files (DEC-03).
- **`MOISTURE`:** Strip `%`, parse numeric values within plausible bounds (`0.0% – 30.0%`).

## 7.3 Duplicate & Test Row Detection (R4)

- Detect exact duplicate rows across `(TXN_NO, TXN_DATE, TYPE, PARTY_NAME, VARIETY, QTY, UNIT, RATE)` and quarantine duplicates with reason `EXACT_DUPLICATE`.
- Detect test/dummy rows (e.g., `TEST`, `DEMO`, `0` quantity/rate) and quarantine with reason `TEST_ROW`.

## 7.4 PII Leakage Check (R11, Acceptance #6)

- Automated regex and column-name scan across all output Parquet files, SQL tables, logs, and report artifacts verifying **zero** farmer names or 10-digit mobile numbers appear outside the raw input zip file.

## 7.5 Public Market Data Validation (R6, R7, R8, Annexure A.2)

- Verify Bharatpur and Nadbai APMC records cover `2025-12-01` to `2026-11-30`.
- Verify modal prices are in `INR/Qtl` matching client standardized units (R8).
- Log missing dates (sundays, mandi holidays, reporting gaps) explicitly in `fact_public_prices` (`is_market_missing = TRUE`) and summarize them in the Data Quality Note without silent interpolation.

## 7.6 Technical Risks & Mitigations

*(Note: `"nt"` oil-row treatment and mandi arrival lab-test usage are settled client rules per DEC-02 and DEC-03 and are not open risks.)*

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **Schema or column-name drift across the 12 monthly files** | Pipeline ingestion failure or misread fields | Per-file schema validation in `schema_checks.py` with explicit column mapping and row-count reconciliation assertions across all 12 files |
| **APMC market holiday or reporting gaps in Agmarknet / data.gov.in** | Distorted daily/weekly market averages if treated as zero | Explicit `is_market_missing = TRUE` holiday flags without silent interpolation; daily comparisons matched strictly on trading days |
| **Optional column absence (e.g., village or payment date) for Should-Have measures (R15, R18)** | Inability to compute days-to-pay or village oil rankings | Core Must-Have tables (`fact_purchases`, `fact_lab_results`, `fact_public_prices`) remain unaffected; optional views gracefully report availability |

---

# 8. Dashboard Design & Performance Targets

## 8.1 Dashboard Objective & Measurable Targets (R19, Section 10)

The Streamlit dashboard is designed for the MD's morning procurement review during the season and must meet three measurable engineering targets:

| Requirement | Measurable Target | Verification Method |
| :--- | :--- | :--- |
| **Dashboard Load Speed** | Cold start & initial render **< 5.0 seconds** on an ordinary laptop (`>= 8 GB RAM`) using pre-aggregated Parquet tables | Timed browser load test before UAT |
| **Mobile Responsiveness** | Zero horizontal scrolling/overflow and legible KPI cards/charts at `375px` mobile viewport width | Chrome DevTools mobile viewport audit |
| **One-Command Rebuild** | Single CLI command (`make build`) rebuilds all tables, checks, and artifacts from raw inputs in **< 60 seconds** | Clean Docker container execution test |

## 8.2 Proposed Dashboard Sections

1. **Executive KPI Overview:** Total mustard purchased (`Qtl`), volume-weighted average paid price on **42% oil basis** (`INR/Qtl`), Bharatpur APMC modal price (`INR/Qtl`), net spread (`INR/Qtl`), and Gate vs. Mandi share (`%`).
2. **Paid Price vs. Market (42% Oil Basis – R12 & DEC-01):** Time-series comparison of mill effective 42%-oil price against Bharatpur and Nadbai modal prices, plus raw vs. oil-adjusted price impact.
3. **Gate vs. Mandi Weekly Comparison (42% Oil Basis – R13, DEC-01 & DEC-03):** Weekly side-by-side comparison of mill gate vs. mandi purchase volumes (`Qtl`) and 42%-oil prices (`INR/Qtl`).
4. **MSP Buying Weeks Volume Impact (R14):** Weekly procurement volume chart with shaded bands highlighting government MSP buying weeks in Bharatpur district and source citations.
5. **Oil Content, Moisture, Taramira & Context Summary (R16, Rule 6 & DEC-02/04):** Oil content distribution across lots (showing flagged `"nt"` rows assigned to 42%), Rule 3 discrepancy summary count for the Accountant, a separate summary card for `Taramira` purchases, and a **context-only** reference summary of `Tel bikri` / `Khal bikri` sales kept strictly separate from purchase prices.

## 8.3 Dashboard Data & Privacy Rules

- Zero farmer names or phone numbers displayed anywhere (only aggregated metrics or anonymized `farmer_code` counts).
- Missing APMC market days displayed as gaps—never plotted as `INR 0`.
- Every chart explicitly displays measurement units (`Qtl` or `INR/Qtl`).

---

# 9. Reporting and Deliverables

Per BRD Section 7.6 and Annexure A.5, Release v1.0.0 (due 21 Jan 2027) delivers:

1. **Tagged GitHub Repository:** Reproducible Python/DuckDB/Streamlit codebase, `Dockerfile`, GitHub Actions CI workflow, and repository decision log (`design.md` Section 16).
2. **Design Document (`design.md`):** This document, approved in writing by the client before proceeding past the first data slice.
3. **Streamlit Dashboard:** Deployed on the test server and runnable locally via one command (`make dashboard`).
4. **Findings Report (`<= 6` pages – R20):** Concise executive report answering the MD's and Purchase Director's core questions, with every finding traced to a specific SQL table.
5. **Data Quality Note (`data_quality_note.md` – R21):** Complete accounting of all 4,468 rows, schema anomalies, duplicate/test rows removed, `"nt"` rows assigned to 42% and flagged, and Agmarknet missing market days.
6. **Run Logs & Release Note:** Automated validation logs for all 12 monthly files plus an 8-minute demo walkthrough video.

---

# 10. Repository Structure

```text
HarvestIQ/
│
├── data/
│   ├── raw/
│   │   ├── client/
│   │   └── market/
│   │
│   ├── processed/
│   │   ├── clean/
│   │   └── exceptions/
│   │
│   └── analytics/
│
├── src/
│   ├── ingestion/
│   │   ├── client_loader.py
│   │   └── market_loader.py
│   │
│   ├── validation/
│   │   ├── schema_checks.py
│   │   ├── transaction_checks.py
│   │   └── market_checks.py
│   │
│   ├── cleaning/
│   │   ├── transaction_cleaning.py
│   │   └── unit_standardization.py
│   │
│   ├── analytics/
│   │   ├── channel_analysis.sql
│   │   ├── oil_basis_pricing.sql
│   │   ├── moisture_deductions.sql
│   │   ├── msp_impact_analysis.sql
│   │   └── market_comparison.sql
│   │
│   └── pipeline/
│       └── main.py
│
├── dashboard/
│   └── app.py
│
├── reports/
│   ├── findings_report.md
│   └── data_quality_note.md
│
├── tests/
│   ├── test_ingestion.py
│   ├── test_validation.py
│   ├── test_cleaning.py
│   └── test_analytics.py
│
├── docs/
│   └── data_dictionary.md
│
├── design.md
├── README.md
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── .github/
    └── workflows/
        └── ci.yml
             
```

This is a proposed structure. The final repository layout should be aligned with the team's agreed implementation.

---

# 11. Testing & Acceptance Verification Strategy

Every acceptance criterion in BRD Section 12 is mapped to an automated test:

1. **Monthly Row Reconciliation (Acceptance #1):** `test_reconciliation` verifies every monthly file's row count equals `loaded + taramira + quarantined` with a documented reason for each excluded row.
2. **Rate Conversion Accuracy (Acceptance #2):** `test_rate_rule2` verifies 100% of rows with `RATE < 200` are multiplied by 100 and all output rates are `INR/Qtl`.
3. **Hand-Calculated Oil-Basis Match (Acceptance #3):** `test_oil_basis_worked_example` verifies a reference day's 42% oil-basis calculation against an exact hand-worked calculation (including `"nt"` assigned to 42% & flagged and half-point truncation on both oil and moisture).
4. **MSP Weeks & Sources (Acceptance #4):** `test_msp_metadata` verifies every `is_msp_buying_week = TRUE` flag includes a non-empty official government source reference.
5. **Clean-Machine Idempotency (Acceptance #5):** `test_idempotency` runs `make build` twice consecutively in a clean Docker container and asserts identical Parquet checksums and row counts.
6. **Zero PII Exposure (Acceptance #6):** `test_no_pii` scans all output Parquet tables, logs, and Markdown reports to confirm zero farmer names or phone numbers appear outside `data/raw/`.
7. **Client UAT & 5-Scenario Walkthrough (Acceptance #7):** Pre-UAT rehearsal against five typical season-review queries (e.g., comparing March–June gate vs. Bharatpur mandi prices on a 42% oil basis, checking specific MSP weeks, inspecting Rule 3 variances).

---

# 12. Implementation Sequence and Approval Gate

Aligned with BRD Section 13 timeline:

| Milestone | Activity | Deliverable / Gate |
| :--- | :--- | :--- |
| **Day 3** | **BRD review & initial client queries** | **Team list of questions covering BRD, the 12 monthly files, and report formats sent to Pooja Garg** |
| **Day 7** | **Design Document Submission** | **`design.md` submitted to Pooja Garg; revised with client feedback & Decision Log; build past first slice PAUSED until written OK** |
| **Day 10** | First working slice on test server | All 12 files loaded & reconciled + 1 month of Bharatpur/Nadbai public prices joined |
| **Day 9–11** | Client change window | Team responds within 2 working days with impact, effort, and risk if 1 change raised |
| **Day 14** | Full cleaning & public market load | Data quality note + clean tables for all 12 months + full public APMC dataset |
| **Day 20** | Measures & dashboard complete | All R12–R18 measures & Streamlit dashboard live on test address |
| **Day 24** | User Acceptance Testing (UAT) | Client tests dashboard and shares findings |
| **Day 27–30** | Client walkthrough | Ms. Garg runs 5 season-review scenarios on test server via Team Workspace |
| **Last Day** | Release v1.0.0 Handover | Tagged repo, dashboard, reports (`<= 6` pages), data quality note, and `<= 8` min demo video |

**Governance Rule:** Build work past the first data slice is strictly paused until written approval or "OK" is received from **Pooja Garg** and recorded in Section 14 below.

---

## 13. Team List of Questions for Client

### 13.1 Business Rules & Lab Data
1. When `OIL_PCT` has `"nt"` (not tested) or a blank space, should we exclude those rows from the 42% oil-basis price averages, or assume they had `42%` standard oil? *(Settled in DEC-02: Use 42% and flag.)*
2. For decimal values like `40.5` and `42.5` in `OIL_PCT` and `6.5` in `MOISTURE`, should half-points be rounded down to the nearest full percentage point (for example, `42.5%` treated as `42%` with no half-point adjustment)? *(Recorded in DEC-06: Full-point truncation applied to both oil and moisture.)*
3. When mustard is purchased from Bharatpur and Nadbai mandis and brought to the mill, is its oil content tested at the mill gate, or should untested mandi lots follow the same rule as `"nt"` rows? *(Settled in DEC-03: Mandi lots were tested on arrival at the mill; use their arrival lab results from the same file.)*
4. Should non-purchase sales entries (`Tel bikri`, `Khal bikri`, `Sale`) remain completely excluded from the Release v1.0.0 procurement tables, or should their totals be shown in a separate reference-only summary box? *(Settled in DEC-04: Do not mix oil and cake sales into purchase price analysis; context only.)*
5. When comparing manual munim entries in the ledger against the automated 42% oil-basis formula, is a **₹1.00** difference per lot the right threshold for flagging a discrepancy? *(Recorded in DEC-07.)*
6. Are there any specific local mandi or procurement centre dates (such as NAFED or Rajfed centres in Bharatpur and Nadbai) that Braj Oil tracks as MSP competition weeks in addition to official state dates?

### 13.2 Twelve Monthly Excel Files (`BOGM_sarson_Dec25_Nov26.zip`)
7. Should `PUR` in `TYPE` be treated as a regular purchase alongside `Kharid` and `Purchase`, and should `Tara` in `VARIETY` be grouped with `Taramira` (kept separate from mustard averages)? *(Recorded in DEC-05.)*
8. Beyond the 11 core fields listed in the BRD, which extra columns in the monthly Excel sheets should we use for:
   * Identifying **Mill Gate vs. Mandi** purchases (e.g., via `TXN_NO` prefix like `BR...`, a market/channel column, or party/broker name)?
   * Identifying **farmer village names** (for village-level oil analysis) and **actual payment dates** (for days-to-pay calculation), if recorded in the files?
   * Which remaining extra columns should we ignore or exclude from reporting?
9. Do all 12 monthly files (Dec 2025 – Nov 2026) have the exact same column structure, or do certain months contain different or additional columns?
10. When the same `TXN_NO` appears more than once, should we remove only exact full-row duplicates while keeping split weighments/trolleys under the same voucher number?
11. Does the `RATE` column in the ledger show the starting base rate before oil/moisture adjustments, or the final rate after munim adjustments?

### 13.3 Report & Dashboard Formats
12. Would you prefer the 6-page Findings Report delivered as both a formatted **PDF** and a **Markdown** file, with local terms like *Sarson*, *Bori*, *Kharid*, and *Mandi* included alongside English explanations?
13. Alongside the Data Quality Note, would your Accountant like downloadable **CSV/Excel** files listing every removed duplicate/non-purchase row and every lot where the ledger calculation differed from the 42% oil rule?
14. When opening the dashboard on mobile or laptop, should it default to the **full 12-month season (Dec 2025 – Nov 2026)** or the **peak arrival quarter (March – June 2026)** with a toggle to switch views?

---

# 14. Approval and Change History

## Document Status

| Field | Value |
| --- | --- |
| Document | HarvestIQ Release v1.0.0 Design Document (`design.md`) |
| BRD Reference | `LV/DEL/BRD/2026-255` |
| Version | 1.3 |
| Prepared date | 26 December 2026 |
| Team client questions sent | Yes — covering BRD, 12 monthly files, and report formats (Section 13) |
| Sent to client date | `26 December 2026` (v1.1); `27 December 2026` (v1.2 & v1.3 final revisions) |
| Client contact | Pooja Garg, Director, Purchase (Braj Oil and General Mills Pvt. Ltd.) |
| Client approval date | Pending |
| Approval status | Revised v1.3 per client instructions; awaiting final written approval / OK |
| Build beyond first data slice | **PAUSED** until written approval is received |

## Change History

| Version | Date | Description |
| :--- | :--- | :--- |
| 1.0 | 26 December 2026 | Initial technical design document prepared from BRD v1.0 for client review |
| 1.1 | 26 December 2026 | Added complete Team List of Questions sent to client covering BRD rules, the 12 monthly ledger files, and report/dashboard formats (Section 13) |
| 1.2 | 27 December 2026 | Incorporated Pooja Garg's initial review directives and added Section 16 Decision Log |
| 1.3 | 27 December 2026 | Stated exact 42% oil-basis purchase price formula (`oil_basis_price_per_qtl = rate_per_qtl / (1 + 0.02 * trunc(oil_pct_clean - 42))`) in `fact_purchases` and Section 6.4; removed `"nt"` and mandi arrival lab tests from open risks; explicitly confirmed full-point truncation applies to both oil and moisture in Section 6 and Decision Log (`DEC-06`) |

## Client Approval Record

* **Client representative:** Pooja Garg (Director, Purchase – Braj Oil and General Mills Pvt. Ltd.)
* **Approval decision:** Pending final written OK after v1.3 updates
* **Approval date:** Pending
* **Written authorization reference / comments:** Client review received 27 Dec 2026 confirming Points 1–4 and requesting explicit 42% purchase-price formula in `fact_purchases`, removal of `"nt"` and mandi lab tests as open risks, and explicit confirmation of full-point truncation for both oil and moisture (all updated in v1.3)

---

# 15. Team Ownership & Work Division (4 Members)

Each of the four team members owns one core technical area—with active members owning the critical data pipeline and market analytics paths and providing backup support across all deliverables:

| Area | Named Owner | Role | Backup Support | Repository Files Owned |
| :--- | :--- | :--- | :--- | :--- |
| **Loading** | **Teerdhanadh** *(Active)* | Primary Owner | Mounika | `src/ingestion/client_loader.py`, `src/cleaning/` |
| **Validation** | **Mounika** *(Active)* | Primary Owner | Teerdhanadh | `src/validation/`, `tests/test_validation.py` |
| **Market Data** | **Paankaj Siingh** | Primary Owner | Teerdhanadh | `src/ingestion/market_loader.py`, `src/analytics/*.sql` |
| **Dashboard** | **Shravani Bodkhe** | Primary Owner | Teerdhanadh & Mounika | `dashboard/app.py`, `reports/` |

---

# 16. Decision Log & Recorded Assumptions

| Decision ID | Date | Topic | Recorded Rule / Assumption | Authority / Source |
| :--- | :--- | :--- | :--- | :--- |
| **DEC-01** | 27 Dec 2026 | Universal 42% Oil Basis & Purchase Price Formula | Every mustard purchase row in `fact_purchases` is normalized to the 42% oil basis via `oil_basis_price_per_qtl = rate_per_qtl / (1 + 0.02 * trunc(oil_pct_clean - 42))`, and every price comparison (mandi vs. mill gate and Bharatpur/Nadbai APMC modal spreads) uses this 42% basis. | Pooja Garg (Client Directive) |
| **DEC-02** | 27 Dec 2026 | `"nt"` (Not Tested) Oil Rows (Settled) | Rows marked `"nt"` (or blank) in `OIL_PCT` are assigned `42.0%` (`oil_adjustment_factor = 1.00`, `oil_basis_price_per_qtl = rate_per_qtl`) and flagged (`is_nt_oil_defaulted = TRUE`, `oil_status = 'NOT_TESTED'`). Settled rule; not an open risk. | Pooja Garg (Client Directive) |
| **DEC-03** | 27 Dec 2026 | Mandi Lot Arrival Lab Results (Settled) | Mandi lots were tested on arrival at the mill, and those arrival lab test results are in the same monthly files; they are used directly in `oil_basis_price_per_qtl` and never treated as untested or listed as a risk. | Pooja Garg (Client Directive) |
| **DEC-04** | 27 Dec 2026 | Oil & Cake Sales (`Tel bikri`, `Khal bikri`) | Non-purchase sales entries (`Tel bikri`, `Khal bikri`, `Sale`) are never mixed into purchase price or procurement calculations; they are isolated and shown for **context only**. | Pooja Garg (Client Directive) |
| **DEC-05** | 27 Dec 2026 | Ledger Abbreviations (`PUR`, `Tara`) | `PUR` in `TYPE` is standardized as a valid mustard purchase alongside `Kharid` and `Purchase`; `Tara` in `VARIETY` is grouped with `Taramira` in `fact_taramira_purchases` (Rule 6). | Team Working Assumption |
| **DEC-06** | 27 Dec 2026 | Full-Point Truncation for Both Oil and Moisture | Per Rule 3 and Rule 4 ("each full percentage point"), half-point lab readings are truncated to full percentage points for **both oil** (`trunc(oil_pct_clean - 42)`, e.g., `42.5%` → `42%`) **and moisture** (`floor(moisture_pct_clean - 8)`, e.g., `6.5%` → `6%`, `8.5%` → `8%`), with zero half-point adjustments. | Pooja Garg & Team Decision Log |
| **DEC-07** | 27 Dec 2026 | Munim Settlement Audit Threshold | Lots where recorded ledger settlement amounts diverge from the automated Rule 3 / Rule 4 formula by more than `INR 1.00` are flagged in `audit_rule3_discrepancies` for Accountant review. | Team Working Assumption |
| **DEC-08** | 27 Dec 2026 | APMC Holiday & Missing Day Handling | Missing public APMC records on Sundays, mandi holidays, or reporting gaps are explicitly flagged (`is_market_missing = TRUE`) and documented without silent price interpolation. | Team Working Assumption |
| **DEC-09** | 02 Jan 2027 | Village Oil Content Ranking & Phase 1 Scope Trade-Off | Villages are ranked strictly on lots with valid lab `OIL_PCT` readings with sample coverage (`tested_lots / total_lots`) shown per village; blank/unmatched village lots are excluded from ranking and shown in a dashboard banner; team-defined minimum tested-lot threshold (`>= 5`) is displayed on the dashboard; Multi-Mandi Price Spread and Seasonal Trend Drill-Downs move to Phase 1.1. | Pooja Garg (Approved CR, 02 Jan 2027) |

---

**End of Document**

*HarvestIQ Phase 1: Data Foundation and Market Analytics | Braj Oil and General Mills Pvt. Ltd., Bharatpur*  
**DATE OF SEND: 26/12/2026 (v1.1) | 27/12/2026 (v1.2 & v1.3)**
