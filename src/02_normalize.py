"""
Week 3 Deliverable: Price Normalization
AI-4 Price Aggregation Engine

- Standardises price_inr to float with 2 decimal places
- Parses quantity into qty_value (float) + qty_unit (str)
- Builds sku_key composite for cross-platform matching
- Flags any remaining dirty rows
"""

import pandas as pd
import numpy as np
import re
import os

PROCESSED_DIR = os.path.join(os.path.dirname(__file__), "../data/processed")
INPUT = os.path.join(PROCESSED_DIR, "price_dataset.csv")
OUTPUT = os.path.join(PROCESSED_DIR, "normalized_price_data.csv")

# Unit normalisation map — convert everything to base SI units for comparison
UNIT_TO_BASE = {
    "ml":  ("ml",   1.0),
    "l":   ("ml",   1000.0),
    "g":   ("g",    1.0),
    "kg":  ("g",    1000.0),
    "pcs": ("pcs",  1.0),
    "pc":  ("pcs",  1.0),
}

QTY_PATTERN = re.compile(r"^(\d+(?:\.\d+)?)\s*([a-zA-Z]+)$")


def parse_quantity(qty_str):
    """Parse '200 ml' → (200.0, 'ml', 200.0, 'ml')
    Returns: qty_value, qty_unit, qty_base_value, qty_base_unit
    """
    if pd.isnull(qty_str):
        return np.nan, None, np.nan, None
    m = QTY_PATTERN.match(str(qty_str).strip())
    if not m:
        return np.nan, None, np.nan, None
    value = float(m.group(1))
    unit = m.group(2).lower()
    if unit in UNIT_TO_BASE:
        base_unit, multiplier = UNIT_TO_BASE[unit]
        base_value = value * multiplier
    else:
        base_unit, base_value = unit, value
    return value, unit, base_value, base_unit


def normalize_price(price_series):
    """Coerce price to float, round to 2dp."""
    return pd.to_numeric(price_series, errors="coerce").round(2)


def build_sku_key(df):
    """Composite key for cross-platform product matching."""
    return (
        df["product_name"].str.strip().str.lower()
        + " | "
        + df["brand"].str.strip().str.lower()
        + " | "
        + df["qty_value"].astype(str)
        + df["qty_unit"].fillna("")
    )


def normalize(df):
    print(f"Input rows: {len(df)}")

    # 1. Normalise price
    df["price_inr"] = normalize_price(df["price_inr"])
    bad_price = df["price_inr"].isnull().sum()
    if bad_price:
        print(f"  ⚠ {bad_price} rows with unparseable price_inr — will be flagged")

    # 2. Parse quantity
    parsed = df["quantity"].apply(parse_quantity)
    df["qty_value"]      = parsed.apply(lambda x: x[0])
    df["qty_unit"]       = parsed.apply(lambda x: x[1])
    df["qty_base_value"] = parsed.apply(lambda x: x[2])
    df["qty_base_unit"]  = parsed.apply(lambda x: x[3])
    bad_qty = df["qty_value"].isnull().sum()
    if bad_qty:
        print(f"  ⚠ {bad_qty} rows with unparseable quantity")

    # 3. Normalise text fields
    df["product_name"] = df["product_name"].str.strip()
    df["brand"]        = df["brand"].str.strip()
    df["category"]     = df["category"].str.strip()
    df["platform"]     = df["platform"].str.strip()

    # 4. Build SKU key
    df["sku_key"] = build_sku_key(df)

    # 5. Flag dirty rows
    df["is_valid"] = (
        df["price_inr"].notna() &
        df["qty_value"].notna() &
        df["product_name"].notna() &
        df["product_id"].notna()
    )
    invalid = (~df["is_valid"]).sum()
    print(f"  Valid rows: {df['is_valid'].sum()} | Invalid/flagged: {invalid}")

    # 6. Price per unit (e.g. ₹/g or ₹/ml) for fair comparison
    df["price_per_base_unit"] = (df["price_inr"] / df["qty_base_value"]).round(4)

    print(f"Output rows: {len(df)}")
    return df


if __name__ == "__main__":
    print("=== Week 3: Price Normalization ===\n")
    os.makedirs(PROCESSED_DIR, exist_ok=True)

    df = pd.read_csv(INPUT)
    df = normalize(df)

    out_cols = [
        "product_id", "product_name", "brand", "category",
        "price_inr", "quantity", "qty_value", "qty_unit",
        "qty_base_value", "qty_base_unit", "price_per_base_unit",
        "platform", "city", "scraped_at", "sku_key", "is_valid", "source_file"
    ]
    df[out_cols].to_csv(OUTPUT, index=False)
    print(f"\n✓ Saved: {OUTPUT}")

    print("\nSample output:")
    print(df[out_cols].head(5).to_string(index=False))
