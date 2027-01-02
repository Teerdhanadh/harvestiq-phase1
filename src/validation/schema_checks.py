from pathlib import Path
import pandas as pd
import pandera.pandas as pa
from pandera import Column, Check, DataFrameSchema

STAGED_PATH = Path("data/interim/client_staged.parquet")
EXCEPTIONS_CSV = Path("data/processed/exceptions/duplicates_and_test_rows.csv")
REPORT_CSV = Path("docs/validation_report.csv")

# --- Adjust these column names if your CSV headers differ ---
COL_DATE = "TXN_DATE"
COL_TYPE = "TYPE"
COL_VARIETY = "VARIETY"
COL_QTY = "QTY"
COL_UNIT = "UNIT"
COL_RATE = "RATE"
COL_OIL = "OIL_PCT"
COL_MOISTURE = "MOISTURE"
COL_NAME = "PARTY_NAME"
COL_PHONE = "MOBILE"

def get_explicit_column_checks() -> dict[str, tuple[str, Column]]:
    """Every column has an explicit written rule description + Pandera Column check."""
    return {
        COL_DATE: (
            "Not empty; date within 2025-12-01 to 2026-11-30",
            Column(
                str,
                checks=[
                    Check(lambda s: s.str.strip().ne(""), error="Date is empty"),
                    Check(
                        lambda s: pd.to_datetime(s, dayfirst=True, errors="coerce").between("2025-12-01", "2026-11-30"),
                        error="Date outside Dec 2025 - Nov 2026",
                    ),
                ],
                required=False,
            ),
        ),
        COL_TYPE: (
            "Not empty; valid transaction type text",
            Column(str, checks=Check(lambda s: s.str.strip().ne(""), error="Transaction type is empty"), required=False),
        ),
        COL_VARIETY: (
            "Not empty; valid crop variety text",
            Column(str, checks=Check(lambda s: s.str.strip().ne(""), error="Crop variety is empty"), required=False),
        ),
        COL_QTY: (
            "Not empty; number only (> 0)",
            Column(
                str,
                checks=Check(
                    lambda s: pd.to_numeric(s.str.replace(",", "", regex=False), errors="coerce").gt(0),
                    error="Quantity must be numeric > 0",
                ),
                required=False,
            ),
        ),
        COL_UNIT: (
            "Not empty; allowed unit (QTL, BORI, KG, TONNE)",
            Column(
                str,
                checks=Check(
                    lambda s: s.str.strip().str.upper().isin({"QTL", "QUINTAL", "QTLS", "BORI", "BAG", "KG", "KGS", "TONNE", "MT"}),
                    error="Unknown unit",
                ),
                required=False,
            ),
        ),
        COL_RATE: (
            "Not empty; number only (> 0)",
            Column(
                str,
                checks=Check(
                    lambda s: pd.to_numeric(s.str.replace(",", "", regex=False), errors="coerce").gt(0),
                    error="Rate must be numeric > 0",
                ),
                required=False,
            ),
        ),
        COL_OIL: (
            "Number only between 25 and 50 when present",
            Column(
                str,
                checks=Check(
                    lambda s: s.str.strip().eq("") | pd.to_numeric(s, errors="coerce").between(25.0, 50.0),
                    error="Oil % out of range (25-50)",
                ),
                required=False,
            ),
        ),
        COL_MOISTURE: (
            "Number only between 0 and 25 when present",
            Column(
                str,
                checks=Check(
                    lambda s: s.str.strip().eq("") | pd.to_numeric(s, errors="coerce").between(0.0, 25.0),
                    error="Moisture % out of range (0-25)",
                ),
                required=False,
            ),
        ),
        COL_NAME: (
            "Not empty; not a TEST/DUMMY entry",
            Column(
                str,
                checks=Check(
                    lambda s: s.str.strip().ne("") & ~s.str.upper().str.contains("TEST|DUMMY|SAMPLE", na=False),
                    error="Empty or test party name",
                ),
                required=False,
            ),
        ),
        COL_PHONE: (
            "10-digit mobile number when provided",
            Column(
                str,
                checks=Check(
                    lambda s: s.str.strip().eq("") | s.str.replace(r"\D+", "", regex=True).str.len().eq(10),
                    error="Mobile number is not 10 digits",
                ),
                required=False,
            ),
        ),
    }

def run_validation_on_load() -> None:
    EXCEPTIONS_CSV.parent.mkdir(parents=True, exist_ok=True)
    REPORT_CSV.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(STAGED_PATH)
    explicit_checks = get_explicit_column_checks()

    # Ensure EVERY column in the loaded file has a written check
    schema_cols = {}
    rule_descriptions = {}
    for col in df.columns:
        if col in explicit_checks:
            rule_descriptions[col], schema_cols[col] = explicit_checks[col]
        else:
            rule_descriptions[col] = "Required column present and non-null string on load"
            schema_cols[col] = Column(str, nullable=False, required=True)

    schema = DataFrameSchema(schema_cols, strict=False)

    # Run Pandera validation across every column
    failures_by_col = {}
    try:
        schema.validate(df, lazy=True)
    except pa.errors.SchemaErrors as err:
        failures_by_col = err.failure_cases.groupby("column").size().to_dict()

    print("\n--- TASK 3: PER-COLUMN VALIDATION RESULTS ON LOAD ---")
    report_rows = []
    for col in df.columns:
        fail_count = int(failures_by_col.get(col, 0))
        status = "PASS" if fail_count == 0 else "FAIL"
        print(f"[{status}] {col:<18} | rule: {rule_descriptions[col]} | failed_rows={fail_count}")
        report_rows.append(
            {
                "column_name": col,
                "written_rule": rule_descriptions[col],
                "rows_checked": len(df),
                "failed_rows": fail_count,
                "validation_result": status,
            }
        )

    pd.DataFrame(report_rows).to_csv(REPORT_CSV, index=False)

    # List duplicate rows and test rows with an explicit reason for each row
    biz_cols = [c for c in df.columns if not c.startswith("_")]
    dup_mask = df.duplicated(subset=biz_cols, keep="first")

    qty_num = pd.to_numeric(df[COL_QTY].astype(str).str.replace(",", "", regex=False), errors="coerce") if COL_QTY in df.columns else pd.Series(1, index=df.index)
    rate_num = pd.to_numeric(df[COL_RATE].astype(str).str.replace(",", "", regex=False), errors="coerce") if COL_RATE in df.columns else pd.Series(1, index=df.index)
    name_up = df[COL_NAME].astype(str).str.strip().str.upper() if COL_NAME in df.columns else pd.Series("", index=df.index)

    test_mask = (
        qty_num.isna()
        | (qty_num <= 0)
        | rate_num.isna()
        | (rate_num <= 0)
        | name_up.str.contains("TEST|DUMMY|SAMPLE", na=False)
    )

    exceptions = df[dup_mask | test_mask].copy()
    reasons = []
    for idx in exceptions.index:
        if dup_mask.at[idx] and test_mask.at[idx]:
            reasons.append("Duplicate row AND test/zero quantity or rate")
        elif dup_mask.at[idx]:
            reasons.append("Exact duplicate of an earlier transaction row in load")
        else:
            reasons.append("Test entry or zero/missing quantity or rate")

    exceptions["reason"] = reasons

    # Strip raw PII before saving exception CSV
    safe_cols = [c for c in ["_source_file", "_source_row_num", COL_DATE, COL_TYPE, COL_VARIETY, COL_QTY, COL_UNIT, COL_RATE, "reason"] if c in exceptions.columns]
    exceptions[safe_cols].to_csv(EXCEPTIONS_CSV, index=False)

    print("\n--- DUPLICATES & TEST ROWS LISTED ---")
    print(f"Duplicate rows listed : {int(dup_mask.sum())}")
    print(f"Test/zero rows listed : {int(test_mask.sum())}")
    print(f"Saved exception file  : {EXCEPTIONS_CSV}")
    print(f"Saved column report   : {REPORT_CSV}")

if __name__ == "__main__":
    run_validation_on_load()
