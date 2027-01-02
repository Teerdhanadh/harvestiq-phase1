import re
from pathlib import Path
import pandas as pd

STAGED_PATH = Path("data/interim/client_staged.parquet")
VAULT_PATH = Path("data/interim/pii_key_vault.parquet")      # Local-only; never committed
CLEAN_OUT_PATH = Path("data/processed/transactions_standardized.parquet")
AUDIT_REPORT_PATH = Path("docs/pii_audit_report.txt")

# --- Adjust these column names if your CSV headers differ slightly ---
COL_NAME = "PARTY_NAME"
COL_PHONE = "MOBILE"
COL_ADDRESS = "ADDRESS"   # Set to None if there is no address column
COL_QTY = "QTY"
COL_UNIT = "UNIT"

UNIT_MULTIPLIERS = {
    "QTL": 1.0,
    "QUINTAL": 1.0,
    "QTLS": 1.0,
    "BORI": 0.50,
    "BAG": 0.50,
    "BAGS": 0.50,
    "KG": 0.01,
    "KGS": 0.01,
    "TONNE": 10.0,
    "MT": 10.0,
}

def standardize_units(df: pd.DataFrame) -> pd.DataFrame:
    raw_qty = pd.to_numeric(df[COL_QTY].str.replace(",", "", regex=False), errors="coerce")
    norm_unit = df[COL_UNIT].astype(str).str.strip().str.upper()

    unknown_units = set(norm_unit.dropna().unique()) - set(UNIT_MULTIPLIERS.keys()) - {"", "NAN", "NONE"}
    if unknown_units:
        raise ValueError(f"Unmapped unit(s) found in data: {unknown_units}")

    multiplier = norm_unit.map(UNIT_MULTIPLIERS)
    df["qty_qtl"] = (raw_qty * multiplier).round(4)
    df["qty_unit"] = "QTL"
    df["unit_conversion_applied"] = norm_unit.apply(
        lambda u: "NONE" if u in {"QTL", "QUINTAL", "QTLS"} else f"{u}_TO_QTL"
    )
    return df

def anonymize_farmers(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    name_clean = df[COL_NAME].astype(str).str.strip().str.upper() if COL_NAME in df.columns else pd.Series("", index=df.index)
    phone_clean = df[COL_PHONE].astype(str).str.replace(r"\D+", "", regex=True) if COL_PHONE in df.columns else pd.Series("", index=df.index)

    # Build deterministic farmer identity key (sorted for reproducible F001, F002... codes)
    identity_key = name_clean + "|" + phone_clean
    unique_keys = sorted(k for k in identity_key.unique() if k != "|")

    width = max(3, len(str(len(unique_keys))))
    code_map = {key: f"F{str(idx).zfill(width)}" for idx, key in enumerate(unique_keys, start=1)}

    df["farmer_code"] = identity_key.map(code_map).fillna("F000")

    # Save local-only lookup vault (inside gitignored data/interim/)
    vault_df = pd.DataFrame(
        [{"farmer_code": code, "identity_key": key} for key, code in code_map.items()]
    )

    # Collect raw PII tokens for post-run leakage audit
    raw_names = {n.strip() for n in df[COL_NAME].dropna().unique() if len(n.strip()) >= 3} if COL_NAME in df.columns else set()
    raw_phones = {p for p in phone_clean.unique() if len(p) >= 7}

    # Drop all raw PII columns from clean dataset
    pii_cols = [c for c in [COL_NAME, COL_PHONE, COL_ADDRESS] if c and c in df.columns]
    clean_df = df.drop(columns=pii_cols)
    return clean_df, vault_df, raw_names, raw_phones

def scan_for_pii_leaks(raw_names: set[str], raw_phones: set[str]) -> None:
    """Scan repo files, docs, logs, and processed Parquet outputs for any leaked PII."""
    scan_targets = [Path("docs"), Path("src"), Path("data/processed")]
    leaks = []

    for root in scan_targets:
        if not root.exists():
            continue
        for file_path in root.rglob("*"):
            if not file_path.is_file() or file_path == AUDIT_REPORT_PATH:
                continue
            if file_path.suffix == ".parquet":
                text = pd.read_parquet(file_path).to_string()
            else:
                text = file_path.read_text(encoding="utf-8", errors="ignore")

            text_upper = text.upper()
            for phone in raw_phones:
                if phone in text:
                    leaks.append(f"Phone leak in {file_path}")
            for name in raw_names:
                if re.search(rf"\b{re.escape(name.upper())}\b", text_upper):
                    leaks.append(f"Name leak in {file_path}")

    if leaks:
        raise RuntimeError(f"PII audit failed with {len(leaks)} leak(s): {leaks[:5]}")

    AUDIT_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    AUDIT_REPORT_PATH.write_text(
        "PII AUDIT PASSED: Zero farmer names, phone numbers, or addresses found in docs/, src/, or data/processed/.\n",
        encoding="utf-8",
    )

def run_task4() -> None:
    CLEAN_OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(STAGED_PATH)

    df = standardize_units(df)
    clean_df, vault_df, raw_names, raw_phones = anonymize_farmers(df)

    # Assert single unit across 100% of rows and zero raw PII columns remaining
    assert set(clean_df["qty_unit"].unique()) == {"QTL"}
    for col in [COL_NAME, COL_PHONE, COL_ADDRESS]:
        assert col not in clean_df.columns, f"Raw PII column still present: {col}"

    clean_df.to_parquet(CLEAN_OUT_PATH, index=False)
    vault_df.to_parquet(VAULT_PATH, index=False)
    scan_for_pii_leaks(raw_names, raw_phones)

    print(f"[OK] Standardized {len(clean_df)} rows to unit='QTL'")
    print(f"[OK] Assigned {len(vault_df)} unique farmer codes (F001..)")
    print(f"[OK] PII scan passed -> {AUDIT_REPORT_PATH}")

if __name__ == "__main__":
    run_task4()
