import json
import os
import re
import pandas as pd


GENERIC_CATEGORIES = {"venture"}


def load_business_funding(file_path: str) -> pd.DataFrame:
    """Load the funding CSV, falling back across common single-byte encodings."""
    for encoding in ("utf-8", "mac_roman", "cp1252", "latin1"):
        try:
            return pd.read_csv(file_path, encoding=encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError("utf-8", b"", 0, 1, f"Unable to decode {file_path}")


def _parse_categories(value: object) -> list[str]:
    """Parse a JSON-encoded category list string into normalized lowercase tags."""
    if pd.isna(value):
        return []
    text = str(value).strip()
    if not text or text == "[]":
        return []
    try:
        parsed = json.loads(text)
        if isinstance(parsed, list):
            return [str(item).strip().lower() for item in parsed if str(item).strip()]
    except json.JSONDecodeError:
        pass
    return [part.strip().lower() for part in text.strip("[]").split(",") if part.strip()]


def _infer_financing_type(row: pd.Series) -> str:
    """Return normalized financing type, falling back to specific category tags."""
    existing = row["financing_type_normalized"]
    if pd.notna(existing) and str(existing).strip():
        return str(existing).strip().lower().replace(" ", "_")

    categories = row["categories"]
    for tag in categories:
        if tag not in GENERIC_CATEGORIES:
            return tag
    if categories:
        return categories[0]
    return "unknown"


def _format_financing_label(normalized: str) -> str:
    """Convert a snake_case financing type into a display label."""
    if normalized == "unknown":
        return "Unknown"
    return " ".join(part.upper() if len(part) <= 2 and any(c.isdigit() for c in part) else part.capitalize() for part in normalized.split("_"))


def _extract_currency(amount_str: object) -> str:
    """Infer ISO currency code from a raw funding amount string."""
    if pd.isna(amount_str):
        return "UNKNOWN"
    text = str(amount_str).strip()
    upper = text.upper()
    if "CAD" in upper:
        return "CAD"
    if "AU$" in upper or "AUD" in upper:
        return "AUD"
    if "£" in text or "GBP" in upper:
        return "GBP"
    if "€" in text or "EUR" in upper:
        return "EUR"
    if "$" in text or "USD" in upper:
        return "USD"
    return "UNKNOWN"


def _normalize_comma_list(value: object, lowercase: bool = True) -> list[str]:
    """Split a comma-separated field into stripped items."""
    if pd.isna(value):
        return []
    items = []
    for part in str(value).split(","):
        cleaned = part.strip()
        if cleaned:
            items.append(cleaned.lower() if lowercase else cleaned)
    return items


def clean_business_funding(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Clean the business funding dataset and return (clean_df, audit_log)."""
    df = raw_df.copy()
    audit_entries: list[dict[str, object]] = []

    def record(step: str, before: int, after: int, affected: int, details: str) -> None:
        audit_entries.append(
            {
                "step": step,
                "rows_before": before,
                "rows_after": after,
                "affected_count": affected,
                "details": details,
            }
        )

    # 1. Standardize column names to snake_case
    original_cols = list(df.columns)
    df.columns = [re.sub(r"\s+", "_", col.strip().lower()) for col in df.columns]
    renamed = sum(1 for a, b in zip(original_cols, df.columns) if a != b)
    record("standardize_columns", len(df), len(df), renamed, "Converted column names to snake_case")

    # 2. Trim string columns and normalize common missing placeholders
    before_rows = len(df)
    trimmed_cells = 0
    for col in df.select_dtypes(include="object").columns:
        series = df[col].astype("string").str.strip()
        series = series.replace({"": pd.NA, "N/A": pd.NA, "n/a": pd.NA, "NA": pd.NA, "null": pd.NA})
        trimmed_cells += int((df[col].astype("string") != series).fillna(False).sum())
        df[col] = series
    if "website_domain" in df.columns:
        df["website_domain"] = df["website_domain"].str.lower()
    record("normalize_text", before_rows, len(df), trimmed_cells, "Trimmed whitespace, lowercased domains, normalized N/A values")

    # 3. Remove exact duplicate rows
    before_rows = len(df)
    df = df.drop_duplicates().reset_index(drop=True)
    removed_dups = before_rows - len(df)
    record("drop_exact_duplicates", before_rows, len(df), removed_dups, "Removed exact duplicate rows")

    # 4. Parse ISO timestamps to UTC and coalesce funding_date
    for col in ("effective_date", "found_at"):
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], utc=True, errors="coerce")
    imputed_dates = int(df["effective_date"].isna().sum()) if "effective_date" in df.columns else 0
    if "effective_date" in df.columns and "found_at" in df.columns:
        df["funding_date"] = df["effective_date"].fillna(df["found_at"])
    record(
        "parse_dates",
        len(df),
        len(df),
        imputed_dates,
        "Parsed timestamps to UTC and coalesced missing effective_date from found_at into funding_date",
    )

    # 5. Parse categories and backfill missing financing types
    df["categories"] = df["categories"].apply(_parse_categories)
    missing_fin_before = int(df["financing_type_normalized"].isna().sum())
    df["financing_type_normalized"] = df.apply(_infer_financing_type, axis=1)
    missing_label_before = int(df["financing_type"].isna().sum())
    df["financing_type"] = df.apply(
        lambda r: r["financing_type"]
        if pd.notna(r["financing_type"])
        else _format_financing_label(r["financing_type_normalized"]),
        axis=1,
    )
    inferred_from_categories = int(
        (df["financing_type_normalized"] != "unknown").sum() - (len(df) - missing_fin_before)
    )
    record(
        "clean_financing_and_categories",
        len(df),
        len(df),
        missing_fin_before,
        f"Parsed JSON categories; inferred {inferred_from_categories} financing types from categories and labeled {missing_label_before} missing entries",
    )

    # 6. Normalize investors and validate investor counts
    parsed_investors = df["investors"].apply(_normalize_comma_list)
    df["investors"] = parsed_investors.apply(lambda items: ", ".join(items) if items else pd.NA)
    recomputed_counts = parsed_investors.apply(lambda items: len(items) if items else pd.NA).astype("Int64")
    original_counts = pd.to_numeric(df["investors_count"], errors="coerce").astype("Int64")
    mismatched_counts = int((recomputed_counts.fillna(-1) != original_counts.fillna(-1)).sum())
    df["investors_count"] = recomputed_counts
    record(
        "clean_investors",
        len(df),
        len(df),
        mismatched_counts,
        "Normalized investor domains and verified investors_count as nullable Int64",
    )

    # 7. Validate numeric amounts and extract source currency
    before_rows = len(df)
    df["amount_normalized"] = pd.to_numeric(df["amount_normalized"], errors="coerce")
    invalid_amount_mask = df["amount_normalized"].isna() | (df["amount_normalized"] <= 0)
    invalid_amounts = int(invalid_amount_mask.sum())
    if invalid_amounts:
        df = df.loc[~invalid_amount_mask].reset_index(drop=True)
    df["amount_normalized"] = df["amount_normalized"].astype("int64")
    df["currency"] = df["amount"].apply(_extract_currency)
    record(
        "clean_amounts",
        before_rows,
        len(df),
        invalid_amounts,
        "Validated positive numeric amount_normalized and extracted currency code",
    )

    # 8. Normalize source URLs and flag potential same-day domain overlaps
    parsed_urls = df["source_urls"].apply(lambda v: _normalize_comma_list(v, lowercase=False))
    df["source_urls"] = parsed_urls.apply(lambda urls: ", ".join(urls) if urls else pd.NA)
    df["source_count"] = parsed_urls.apply(len).astype("int64")
    df["same_day_domain_overlap"] = df.duplicated(
        subset=["website_domain", "funding_date"], keep=False
    )
    overlap_count = int(df["same_day_domain_overlap"].sum())
    record(
        "normalize_sources_and_flag_overlaps",
        len(df),
        len(df),
        overlap_count,
        "Normalized source_urls, added source_count, and flagged same-day website_domain overlaps",
    )

    audit_log = pd.DataFrame(audit_entries)
    return df, audit_log


# --- Example Usage ---
if __name__ == "__main__":
    # Check current working directory
    print(f"Current working directory: {os.getcwd()}")

    # Define the file path
    file_path = "data/Business Funding Data.csv"

    # Check if the file exists before trying to read it
    if os.path.exists(file_path):
        raw_df = load_business_funding(file_path)
        clean_df, audit_log = clean_business_funding(raw_df)

        print("=== Cleaning Audit Log ===")
        print(audit_log.to_string(index=False))
        print(f"\nClean shape: {clean_df.shape}")
    else:
        # Provide helpful error message with suggestions
        print(f"Error: File not found at '{file_path}'")
        print("\nTroubleshooting steps:")
        print("1. Check if the 'data' folder exists in your current directory")
        print("2. Verify the file name is exactly 'Business Funding Data.csv'")
        print("3. Try using an absolute path, e.g., '/full/path/to/data/Business Funding Data.csv'")
        print("4. List files in current directory:")

        # List files to help user locate the correct path
        if os.path.exists("data"):
            print(f"   Files in 'data/' folder: {os.listdir('data')}")
        else:
            print("   'data/' folder does not exist")
        print(f"   Files in current directory: {os.listdir('.')}")