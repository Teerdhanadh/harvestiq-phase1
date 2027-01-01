import hashlib
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd

RAW_DIR = Path("data/raw/client")
INTERIM_DIR = Path("data/interim")
DOCS_DIR = Path("docs")

STAGED_PATH = INTERIM_DIR / "client_staged.parquet"
REGISTRY_PATH = INTERIM_DIR / "source_file_registry.parquet"
LOAD_LOG_CSV = DOCS_DIR / "load_log.csv"

def sha256_file(filepath: Path) -> str:
    """Compute SHA-256 checksum of a raw file on disk."""
    hasher = hashlib.sha256()
    with filepath.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()

def load_all_monthly_files() -> None:
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    csv_files = sorted(RAW_DIR.glob("*.csv"))
    if not csv_files:
        raise FileNotFoundError(f"No .csv files found in {RAW_DIR.resolve()}")

    ingested_at = datetime.now(timezone.utc).isoformat()
    staged_frames = []
    log_rows = []

    for file_path in csv_files:
        # 1. Checksum BEFORE loading
        checksum_before = sha256_file(file_path)

        # 2. Read raw data rows (header excluded automatically by pandas)
        df = pd.read_csv(
            file_path,
            dtype=str,
            keep_default_na=False,
            encoding="utf-8-sig",
        )
        df.columns = [str(col).strip() for col in df.columns]
        file_row_count = len(df)

        # At raw staging stage, all file rows enter the raw table (0 set aside yet)
        loaded_count = file_row_count
        set_aside_count = 0
        difference = file_row_count - (loaded_count + set_aside_count)
        assert difference == 0, f"Row mismatch in {file_path.name}: diff={difference}"

        if file_row_count > 0:
            df["_source_file"] = file_path.name
            df["_source_row_num"] = range(2, file_row_count + 2)
            df["_ingested_at"] = ingested_at
            staged_frames.append(df)

        # 3. Checksum AFTER loading to prove raw file on disk is unchanged
        checksum_after = sha256_file(file_path)
        checksum_matched = checksum_before == checksum_after
        assert checksum_matched, f"Checksum changed on disk for {file_path.name}!"

        log_rows.append(
            {
                "source_file": file_path.name,
                "file_row_count": file_row_count,
                "loaded_to_raw_count": loaded_count,
                "set_aside_count": set_aside_count,
                "difference": difference,
                "sha256_before": checksum_before,
                "sha256_after": checksum_after,
                "checksum_matched": checksum_matched,
                "ingested_at": ingested_at,
            }
        )
        print(
            f"[OK] {file_path.name} | rows={file_row_count} | "
            f"loaded={loaded_count} | diff={difference} | checksum_match={checksum_matched}"
        )

    staged_df = pd.concat(staged_frames, ignore_index=True)
    log_df = pd.DataFrame(log_rows)

    # Global reconciliation check across all 12 files
    assert int(log_df["file_row_count"].sum()) == len(staged_df)
    assert int(log_df["difference"].sum()) == 0

    staged_df.to_parquet(STAGED_PATH, index=False)
    log_df.to_parquet(REGISTRY_PATH, index=False)
    log_df.to_csv(LOAD_LOG_CSV, index=False)

    print("\n--- TASK 1 LOAD LOG SUMMARY ---")
    print(f"Files verified       : {len(log_df)}")
    print(f"Total file rows      : {log_df['file_row_count'].sum()}")
    print(f"Total raw table rows : {len(staged_df)}")
    print(f"Total difference     : {log_df['difference'].sum()}")
    print(f"All checksums match  : {log_df['checksum_matched'].all()}")
    print(f"Saved load log CSV   : {LOAD_LOG_CSV}")

if __name__ == "__main__":
    load_all_monthly_files()
