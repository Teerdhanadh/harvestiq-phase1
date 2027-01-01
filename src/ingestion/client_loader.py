import hashlib
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw/client")
INTERIM_DIR = Path("data/interim")
STAGED_PATH = INTERIM_DIR / "client_staged.parquet"
REGISTRY_PATH = INTERIM_DIR / "source_file_registry.parquet"

def get_file_hash(filepath: Path) -> str:
    """Create a unique SHA-256 fingerprint for an untouched CSV file."""
    hasher = hashlib.sha256()
    with filepath.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()

def load_all_monthly_files() -> None:
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Find all 12 .csv files in data/raw/client/
    csv_files = sorted(RAW_DIR.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No .csv files found in {RAW_DIR.resolve()}")

    ingested_at = datetime.now(timezone.utc).isoformat()
    all_tables = []
    registry_records = []

    # 2. Read each CSV file as plain text so no leading zeros or formats change
    for file_path in csv_files:
        df = pd.read_csv(
            file_path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )

        # Clean extra spaces around column headers only
        df.columns = [str(col).strip() for col in df.columns]
        rows_in_file = len(df)

        if rows_in_file > 0:
            df["_source_file"] = file_path.name
            df["_source_row_num"] = range(2, rows_in_file + 2)
            df["_ingested_at"] = ingested_at
            all_tables.append(df)

        # Log this file's exact row count and SHA-256 fingerprint
        registry_records.append(
            {
                "source_file": file_path.name,
                "sha256": get_file_hash(file_path),
                "raw_row_count": rows_in_file,
                "ingested_at": ingested_at,
            }
        )
        print(f"Loaded {file_path.name} -> {rows_in_file} rows")

    # 3. Combine all 12 files into one unified table
    staged_df = pd.concat(all_tables, ignore_index=True)
    registry_df = pd.DataFrame(registry_records)

    # 4. Reconciliation check: confirm zero rows were lost
    expected_rows = int(registry_df["raw_row_count"].sum())
    actual_rows = len(staged_df)
    assert expected_rows == actual_rows, (
        f"Row mismatch! CSV files had {expected_rows} rows, Parquet has {actual_rows}"
    )

    # 5. Save both Parquet files locally
    staged_df.to_parquet(STAGED_PATH, index=False)
    registry_df.to_parquet(REGISTRY_PATH, index=False)

    print("\n--- TASK 1 RECONCILIATION SUMMARY ---")
    print(f"Total CSV files loaded   : {len(registry_df)}")
    print(f"Total rows in CSV files  : {expected_rows}")
    print(f"Total rows in Parquet    : {actual_rows}")
    print(f"Saved staged Parquet to  : {STAGED_PATH}")
    print(f"Saved audit registry to  : {REGISTRY_PATH}")

if __name__ == "__main__":
    load_all_monthly_files()
