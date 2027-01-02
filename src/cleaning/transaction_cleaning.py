from pathlib import Path
import duckdb
import pandas as pd

STAGED_PATH = Path("data/interim/client_staged.parquet")
RAW_WITH_STATUS_PATH = Path("data/interim/raw_with_status.parquet")
CLEAN_TABLE_PATH = Path("data/processed/clean_transactions.parquet")
SET_ASIDE_PATH = Path("data/processed/set_aside_rows.parquet")
COUNTS_CSV_PATH = Path("docs/task2_status_counts.csv")

# --- Match these column names to your CSV headers ---
COL_DATE = "TXN_DATE"
COL_TYPE = "TYPE"
COL_VARIETY = "VARIETY"
COL_QTY = "QTY"
COL_UNIT = "UNIT"
COL_RATE = "RATE"
COL_NAME = "PARTY_NAME"
COL_PHONE = "MOBILE"

UNIT_FACTORS = {
    "QTL": 1.0,
    "QUINTAL": 1.0,
    "QTLS": 1.0,
    "BORI": 0.50,
    "BAG": 0.50,
    "KG": 0.01,
    "KGS": 0.01,
    "TONNE": 10.0,
    "MT": 10.0,
}

def count_by_status(df: pd.DataFrame, stage_label: str) -> pd.DataFrame:
    """Run a DuckDB count query grouped by status."""
    con = duckdb.connect()
    con.register("raw_tbl", df)
    res = con.execute(
        """
        SELECT
            COALESCE(NULLIF(status, ''), '(blank)') AS status,
            COUNT(*) AS row_count
        FROM raw_tbl
        GROUP BY 1
        ORDER BY 1
        """
    ).df()
    print(f"\n--- STATUS COUNT QUERY ({stage_label}) ---")
    print(res.to_string(index=False))
    return res

def run_task2() -> None:
    CLEAN_TABLE_PATH.parent.mkdir(parents=True, exist_ok=True)
    COUNTS_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_parquet(STAGED_PATH)
    total_rows = len(df)

    # 1. START HERE: Add status column with default blank value and verify count == total_rows
    df["status"] = ""
    df["set_aside_reason"] = ""
    df["correction_note"] = ""

    initial_counts = count_by_status(df, "BEFORE LABELLING: DEFAULT BLANK")
    assert int(initial_counts["row_count"].sum()) == total_rows
    assert list(initial_counts["status"]) == ["(blank)"]

    # Parse numeric & normalized text fields for rule checks
    qty_num = pd.to_numeric(df[COL_QTY].astype(str).str.replace(",", "", regex=False), errors="coerce")
    rate_num = pd.to_numeric(df[COL_RATE].astype(str).str.replace(",", "", regex=False), errors="coerce")
    unit_norm = df[COL_UNIT].astype(str).str.strip().str.upper()
    type_norm = df[COL_TYPE].astype(str).str.strip().str.upper() if COL_TYPE in df.columns else pd.Series("PURCHASE", index=df.index)
    variety_norm = df[COL_VARIETY].astype(str).str.strip().str.upper() if COL_VARIETY in df.columns else pd.Series("SARSON", index=df.index)

    biz_cols = [c for c in df.columns if not c.startswith("_") and c not in {"status", "set_aside_reason", "correction_note"}]
    is_dup = df.duplicated(subset=biz_cols, keep="first")

    statuses = []
    set_aside_reasons = []
    correction_notes = []
    qty_qtl_vals = []
    rate_qtl_vals = []

    for idx in df.index:
        q = qty_num.at[idx]
        r = rate_num.at[idx]
        u = unit_norm.at[idx]
        t = type_norm.at[idx]
        v = variety_norm.at[idx]
        d_str = str(df.at[idx, COL_DATE]).strip() if COL_DATE in df.columns else "OK"

        # Rule A: Set-aside conditions (each with explicit written reason)
        if is_dup.at[idx]:
            statuses.append("set aside")
            set_aside_reasons.append("Exact duplicate transaction row matching an earlier record.")
            correction_notes.append("")
            qty_qtl_vals.append(None)
            rate_qtl_vals.append(None)
            continue

        if any(word in t for word in ["SALE", "BIKRI", "TEL", "KHAL"]):
            statuses.append("set aside")
            set_aside_reasons.append(f"Non-purchase sale entry ({t}) excluded from mustard seed procurement.")
            correction_notes.append("")
            qty_qtl_vals.append(None)
            rate_qtl_vals.append(None)
            continue

        if "TARAMIRA" in v:
            statuses.append("set aside")
            set_aside_reasons.append("Non-mustard crop (Taramira) segregated from Sarson procurement table.")
            correction_notes.append("")
            qty_qtl_vals.append(None)
            rate_qtl_vals.append(None)
            continue

        if pd.isna(q) or q <= 0 or pd.isna(r) or r <= 0 or d_str in {"", "NONE", "NAN"} or u not in UNIT_FACTORS:
            statuses.append("set aside")
            set_aside_reasons.append("Invalid or test row: zero/missing quantity or rate, missing date, or unmapped unit.")
            correction_notes.append("")
            qty_qtl_vals.append(None)
            rate_qtl_vals.append(None)
            continue

        # Rule B: Valid procurement row — check for stated corrections
        notes = []
        factor = UNIT_FACTORS[u]
        q_qtl = round(float(q) * factor, 4)
        if factor != 1.0:
            notes.append(f"Quantity converted from {u} to QTL (x{factor})")

        r_qtl = float(r)
        if r_qtl < 200:
            r_qtl = round(r_qtl * 100.0, 2)
            notes.append("Per-kg rate (<200) converted to per-QTL (x100)")

        qty_qtl_vals.append(q_qtl)
        rate_qtl_vals.append(r_qtl)

        if notes:
            statuses.append("loaded with correction")
            set_aside_reasons.append("")
            correction_notes.append("; ".join(notes))
        else:
            statuses.append("loaded")
            set_aside_reasons.append("")
            correction_notes.append("")

    df["status"] = statuses
    df["set_aside_reason"] = set_aside_reasons
    df["correction_note"] = correction_notes
    df["qty_qtl"] = qty_qtl_vals
    df["qty_unit"] = "QTL"
    df["rate_per_qtl"] = rate_qtl_vals

    # Anonymize raw farmer PII before writing processed outputs
    if COL_NAME in df.columns or COL_PHONE in df.columns:
        n_s = df[COL_NAME].astype(str).str.strip().str.upper() if COL_NAME in df.columns else pd.Series("", index=df.index)
        p_s = df[COL_PHONE].astype(str).str.replace(r"\D+", "", regex=True) if COL_PHONE in df.columns else pd.Series("", index=df.index)
        keys = n_s + "|" + p_s
        uniq = sorted(k for k in keys.unique() if k != "|")
        w = max(3, len(str(len(uniq))))
        cmap = {k: f"F{str(i).zfill(w)}" for i, k in enumerate(uniq, start=1)}
        df["farmer_code"] = keys.map(cmap).fillna("F000")
        df = df.drop(columns=[c for c in [COL_NAME, COL_PHONE, "ADDRESS"] if c in df.columns])

    # 2. Final status count query: verify 3 labels sum to total_rows with zero blanks/gaps
    final_counts = count_by_status(df, "AFTER LABELLING: FINAL RECONCILIATION")
    allowed_labels = {"loaded", "loaded with correction", "set aside"}
    assert set(final_counts["status"]).issubset(allowed_labels), f"Unexpected status found: {set(final_counts['status'])}"
    assert int(final_counts["row_count"].sum()) == total_rows, "Total count mismatch!"

    set_aside_df = df[df["status"] == "set aside"].copy()
    assert (set_aside_df["set_aside_reason"].str.strip() != "").all(), "Every set-aside row must have a written reason!"

    clean_df = df[df["status"].isin(["loaded", "loaded with correction"])].copy()

    df.to_parquet(RAW_WITH_STATUS_PATH, index=False)
    clean_df.to_parquet(CLEAN_TABLE_PATH, index=False)
    set_aside_df.to_parquet(SET_ASIDE_PATH, index=False)
    final_counts.to_csv(COUNTS_CSV_PATH, index=False)

    print(f"\n[OK] Saved set-aside rows ({len(set_aside_df)}) with written reasons -> {SET_ASIDE_PATH}")
    print(f"[OK] Saved clean rows ({len(clean_df)}) -> {CLEAN_TABLE_PATH}")
    print(f"[OK] Saved status count summary -> {COUNTS_CSV_PATH}")

if __name__ == "__main__":
    run_task2()
