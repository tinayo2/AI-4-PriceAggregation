"""
Week 5 Deliverable: Multi-Seller Price Aggregation
AI-4 Price Aggregation Engine

- Groups all seller prices under a single canonical_product_id
- Computes min/max/avg price per product
- Identifies best offer per product
- Output: aggregated_price_output.csv
"""

import pandas as pd
import os

PROCESSED_DIR = os.path.join(os.path.dirname(__file__), "../data/processed")
INPUT  = os.path.join(PROCESSED_DIR, "product_price_mapping.csv")
OUTPUT = os.path.join(PROCESSED_DIR, "aggregated_price_output.csv")
OFFERS_OUTPUT = os.path.join(PROCESSED_DIR, "all_offers.csv")


def aggregate(df: pd.DataFrame):
    """
    Returns:
      summary_df  — one row per canonical_product_id with price stats
      offers_df   — all individual offers (platform prices) per product
    """

    # ── Offers table: one row per (product × platform × city) ──────────────
    offers = (
        df.groupby(["canonical_product_id", "platform", "city"])
        .agg(
            product_name=("product_name", "first"),
            brand=("brand", "first"),
            category=("category", "first"),
            qty_value=("qty_value", "first"),
            qty_unit=("qty_unit", "first"),
            min_price=("price_inr", "min"),
            max_price=("price_inr", "max"),
            avg_price=("price_inr", "mean"),
            offer_count=("price_inr", "count"),
        )
        .reset_index()
    )
    offers["avg_price"] = offers["avg_price"].round(2)

    # ── Summary table: one row per canonical_product_id ────────────────────
    summary = (
        df.groupby("canonical_product_id")
        .agg(
            product_name=("product_name", "first"),
            brand=("brand", "first"),
            category=("category", "first"),
            qty_value=("qty_value", "first"),
            qty_unit=("qty_unit", "first"),
            global_min_price=("price_inr", "min"),
            global_max_price=("price_inr", "max"),
            global_avg_price=("price_inr", "mean"),
            total_offers=("price_inr", "count"),
            platform_count=("platform", "nunique"),
            platforms=("platform", lambda x: "|".join(sorted(x.unique()))),
        )
        .reset_index()
    )
    summary["global_avg_price"] = summary["global_avg_price"].round(2)
    summary["price_spread"] = (summary["global_max_price"] - summary["global_min_price"]).round(2)

    # Find cheapest platform per product
    cheapest = (
        offers.sort_values("min_price")
        .groupby("canonical_product_id")
        .first()
        .reset_index()[["canonical_product_id", "platform", "min_price"]]
        .rename(columns={"platform": "cheapest_platform", "min_price": "cheapest_price"})
    )
    summary = summary.merge(cheapest, on="canonical_product_id", how="left")

    print(f"Unique products aggregated: {len(summary)}")
    print(f"Total offer rows: {len(offers)}")
    print(f"Products on 2+ platforms: {(summary['platform_count'] >= 2).sum()}")
    print(f"Avg price spread: ₹{summary['price_spread'].mean():.2f}")

    # Category breakdown
    print("\nCategory breakdown:")
    cat_stats = summary.groupby("category").agg(
        products=("canonical_product_id", "count"),
        avg_min=("global_min_price", "mean"),
        avg_max=("global_max_price", "mean"),
    ).round(2)
    print(cat_stats.to_string())

    return summary, offers


if __name__ == "__main__":
    print("=== Week 5: Multi-Seller Aggregation ===\n")

    df = pd.read_csv(INPUT)
    summary, offers = aggregate(df)

    summary.to_csv(OUTPUT, index=False)
    offers.to_csv(OFFERS_OUTPUT, index=False)

    print(f"\n✓ Saved aggregated summary: {OUTPUT}")
    print(f"✓ Saved all offers: {OFFERS_OUTPUT}")

    print("\nTop 5 products by price spread:")
    top = summary.nlargest(5, "price_spread")[
        ["canonical_product_id", "product_name", "brand",
         "global_min_price", "global_max_price", "price_spread",
         "cheapest_platform", "platforms"]
    ]
    print(top.to_string(index=False))
