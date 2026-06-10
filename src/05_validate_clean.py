"""
Week 6 Deliverable: Price Validation & Cleaning
AI-4 Price Aggregation Engine

- Detects outliers using IQR per category
- Flags zero / negative prices
- Flags extreme price-per-unit anomalies
- Output: cleaned_price_data.csv + validation_report.csv
"""

import pandas as pd
import numpy as np
import os

PROCESSED_DIR = os.path.join(os.path.dirname(__file__), "../data/processed")
INPUT  = os.path.join(PROCESSED_DIR, "product_price_mapping.csv")
OUTPUT = os.path.join(PROCESSED_DIR, "cleaned_price_data.csv")
REPORT = os.path.join(PROCESSED_DIR, "validation_report.csv")


def flag_outliers_iqr(df: pd.DataFrame, col: str, group_col: str, factor: float = 1.5) -> pd.Series:
    """Return boolean mask — True where the row is an outlier within its group."""
    outlier = pd.Series(False, index=df.index)
    for group_val in df[group_col].unique():
        mask = df[group_col] == group_val
        sub = df.loc[mask, col]
        Q1, Q3 = sub.quantile(0.25), sub.quantile(0.75)
        IQR = Q3 - Q1
        low = Q1 - factor * IQR
        high = Q3 + factor * IQR
        outlier.loc[mask] = (sub < low) | (sub > high)
    return outlier


def validate_and_clean(df: pd.DataFrame):
    df = df.copy()
    df["flag"] = ""

    # 1. Zero / negative price
    zero_neg = df["price_inr"] <= 0
    df.loc[zero_neg, "flag"] += "ZERO_OR_NEG_PRICE;"
    print(f"  Zero/negative price rows: {zero_neg.sum()}")

    # 2. IQR outliers within category
    iqr_outlier = flag_outliers_iqr(df, "price_inr", "category", factor=1.5)
    df.loc[iqr_outlier, "flag"] += "IQR_OUTLIER;"
    print(f"  IQR outlier rows: {iqr_outlier.sum()}")

    # 3. Price-per-base-unit outliers (stricter — catches format errors)
    ppu_outlier = flag_outliers_iqr(df, "price_per_base_unit", "category", factor=3.0)
    df.loc[ppu_outlier, "flag"] += "PPU_OUTLIER;"
    print(f"  Price-per-unit outlier rows: {ppu_outlier.sum()}")

    # 4. Mark clean vs flagged
    df["is_clean"] = df["flag"] == ""
    df["flag"] = df["flag"].str.rstrip(";")

    total_flagged = (~df["is_clean"]).sum()
    print(f"\n  Total flagged rows: {total_flagged} ({100*total_flagged/len(df):.1f}%)")
    print(f"  Clean rows: {df['is_clean'].sum()}")

    # Validation summary per category
    report = df.groupby(["category", "flag"]).size().reset_index(name="count")
    report = report[report["flag"] != ""].sort_values(["category", "count"], ascending=[True, False])

    return df, report


if __name__ == "__main__":
    print("=== Week 6: Price Validation & Cleaning ===\n")

    df = pd.read_csv(INPUT)
    cleaned, report = validate_and_clean(df)

    # Save full dataset with flags
    cleaned.to_csv(OUTPUT, index=False)
    report.to_csv(REPORT, index=False)

    print(f"\n✓ Saved: {OUTPUT}")
    print(f"✓ Saved validation report: {REPORT}")

    print("\nValidation summary by category:")
    print(report.to_string(index=False))

    print(f"\nClean rows ready for API: {cleaned['is_clean'].sum()}")
    print("\nSample flagged rows:")
    flagged = cleaned[~cleaned["is_clean"]][
        ["canonical_product_id", "product_name", "platform", "price_inr", "flag"]
    ].head(8)
    print(flagged.to_string(index=False))
