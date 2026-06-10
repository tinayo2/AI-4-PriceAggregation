"""
Week 4 Deliverable: Product Mapping Integration
AI-4 Price Aggregation Engine

- Groups platform-local product_ids under a single canonical product_id
- Matches by sku_key (product_name + brand + qty_value + qty_unit)
- Outputs product_price_mapping.csv ready for aggregation
"""

import pandas as pd
import hashlib
import os

PROCESSED_DIR = os.path.join(os.path.dirname(__file__), "../data/processed")
INPUT  = os.path.join(PROCESSED_DIR, "normalized_price_data.csv")
OUTPUT = os.path.join(PROCESSED_DIR, "product_price_mapping.csv")
CATALOG_OUTPUT = os.path.join(PROCESSED_DIR, "product_catalog.csv")


def make_canonical_id(sku_key: str) -> str:
    """Deterministic canonical product_id from sku_key using a short hash."""
    h = hashlib.md5(sku_key.encode()).hexdigest()[:8].upper()
    return f"PROD-{h}"


def build_mapping(df: pd.DataFrame) -> pd.DataFrame:
    """Assign a canonical product_id to each row based on its sku_key."""

    # Only work with valid rows
    valid = df[df["is_valid"] == True].copy()
    invalid = df[df["is_valid"] != True].copy()
    print(f"  Valid rows for mapping: {len(valid)} | Skipping invalid: {len(invalid)}")

    # Generate canonical product_id from sku_key
    valid["canonical_product_id"] = valid["sku_key"].apply(make_canonical_id)

    # Build a product catalog (one row per unique SKU)
    catalog = (
        valid.groupby("canonical_product_id")
        .agg(
            product_name=("product_name", "first"),
            brand=("brand", "first"),
            category=("category", "first"),
            qty_value=("qty_value", "first"),
            qty_unit=("qty_unit", "first"),
            sku_key=("sku_key", "first"),
            platform_count=("platform", "nunique"),
            platforms=("platform", lambda x: "|".join(sorted(x.unique()))),
        )
        .reset_index()
    )
    print(f"  Unique canonical products: {len(catalog)}")
    print(f"  Products on 2+ platforms: {(catalog['platform_count'] >= 2).sum()}")
    print(f"  Products on 3+ platforms: {(catalog['platform_count'] >= 3).sum()}")
    print(f"  Products on all 4 platforms: {(catalog['platform_count'] == 4).sum()}")

    # Merge canonical_product_id back into main data
    mapped = valid[["product_id", "product_name", "brand", "category",
                    "price_inr", "qty_value", "qty_unit", "qty_base_value",
                    "qty_base_unit", "price_per_base_unit",
                    "platform", "city", "scraped_at", "sku_key",
                    "canonical_product_id", "source_file"]].copy()

    return mapped, catalog


if __name__ == "__main__":
    print("=== Week 4: Product Mapping Integration ===\n")

    df = pd.read_csv(INPUT)
    mapped, catalog = build_mapping(df)

    mapped.to_csv(OUTPUT, index=False)
    catalog.to_csv(CATALOG_OUTPUT, index=False)

    print(f"\n✓ Saved mapping: {OUTPUT} ({len(mapped)} rows)")
    print(f"✓ Saved catalog: {CATALOG_OUTPUT} ({len(catalog)} products)")

    print("\nSample mapping:")
    print(mapped[["canonical_product_id", "product_name", "platform", "price_inr"]].head(8).to_string(index=False))

    print("\nSample catalog (multi-platform products):")
    multi = catalog[catalog["platform_count"] >= 2].head(5)
    print(multi[["canonical_product_id", "product_name", "brand", "platform_count", "platforms"]].to_string(index=False))
