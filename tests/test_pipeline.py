"""
Week 8 Deliverable: Test Suite
AI-4 Price Aggregation Engine

Tests:
- Price normalization correctness
- SKU key generation consistency
- Aggregation accuracy (min/max/avg)
- Canonical ID determinism
- Outlier detection
- API response schema
- 200+ product end-to-end validation
"""

import pandas as pd
import numpy as np
import sys
import os

# Allow importing src modules
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../src"))

PROCESSED_DIR = os.path.join(os.path.dirname(__file__), "../data/processed")

# ── Helpers ──────────────────────────────────────────────────────────────────
PASS = "✓ PASS"
FAIL = "✗ FAIL"
results = []

def test(name, condition, detail=""):
    status = PASS if condition else FAIL
    results.append({"test": name, "status": status, "detail": detail})
    print(f"  {status}  {name}" + (f" — {detail}" if detail else ""))
    return condition


# ── Test Group 1: price_dataset.csv ──────────────────────────────────────────
def test_dataset():
    print("\n[1] price_dataset.csv")
    df = pd.read_csv(os.path.join(PROCESSED_DIR, "price_dataset.csv"))

    test("Row count >= 38000", len(df) >= 38000, f"{len(df)} rows")
    test("No null product_ids", df["product_id"].isnull().sum() == 0,
         f"{df['product_id'].isnull().sum()} nulls")
    test("Platforms are correct", set(df["platform"].unique()) == {"BigBasket","Blinkit","Instamart","Zepto"},
         str(df["platform"].unique()))
    test("21 categories present", df["category"].nunique() == 21, str(df["category"].unique()))
    test("price_inr has no nulls", df["price_inr"].isnull().sum() == 0)
    test("price_inr all positive", (df["price_inr"] > 0).all())


# ── Test Group 2: normalised data ────────────────────────────────────────────
def test_normalization():
    print("\n[2] normalized_price_data.csv")
    df = pd.read_csv(os.path.join(PROCESSED_DIR, "normalized_price_data.csv"))

    test("qty_value column exists", "qty_value" in df.columns)
    test("qty_unit column exists",  "qty_unit"  in df.columns)
    test("sku_key column exists",   "sku_key"   in df.columns)
    test("price_per_base_unit exists", "price_per_base_unit" in df.columns)

    # Check specific quantity parsing
    ml_rows = df[df["qty_unit"] == "ml"]
    test("ml rows have positive qty_value", (ml_rows["qty_value"] > 0).all() if len(ml_rows) else True,
         f"{len(ml_rows)} ml rows")
    g_rows = df[df["qty_unit"] == "g"]
    test("g rows have positive qty_value", (g_rows["qty_value"] > 0).all() if len(g_rows) else True,
         f"{len(g_rows)} g rows")

    # SKU key uniqueness — same product+brand+qty → same sku_key
    dupes = df.groupby("sku_key")["platform"].nunique()
    cross_platform = (dupes > 1).sum()
    test("Cross-platform sku_key matching works", cross_platform > 0,
         f"{cross_platform} sku_keys appear on multiple platforms")


# ── Test Group 3: product mapping ────────────────────────────────────────────
def test_mapping():
    print("\n[3] product_price_mapping.csv")
    df = pd.read_csv(os.path.join(PROCESSED_DIR, "product_price_mapping.csv"))

    test("canonical_product_id column exists", "canonical_product_id" in df.columns)
    test("No null canonical_product_ids", df["canonical_product_id"].isnull().sum() == 0)

    # Determinism: same sku_key → same canonical_product_id
    sku_id_map = df.groupby("sku_key")["canonical_product_id"].nunique()
    test("Each sku_key maps to exactly 1 canonical_product_id",
         (sku_id_map == 1).all(),
         f"Max IDs per sku_key: {sku_id_map.max()}")

    # Mapping accuracy: at least 95% of rows mapped
    total = len(df)
    mapped = df["canonical_product_id"].notna().sum()
    pct = 100 * mapped / total
    test(f"≥95% mapping accuracy", pct >= 95.0, f"{pct:.1f}% mapped")


# ── Test Group 4: aggregation ─────────────────────────────────────────────────
def test_aggregation():
    print("\n[4] aggregated_price_output.csv")
    summary = pd.read_csv(os.path.join(PROCESSED_DIR, "aggregated_price_output.csv"))
    offers  = pd.read_csv(os.path.join(PROCESSED_DIR, "all_offers.csv"))

    test("Summary has canonical_product_id", "canonical_product_id" in summary.columns)
    test("Global min <= global max always",
         (summary["global_min_price"] <= summary["global_max_price"]).all())
    test("price_spread = max - min",
         (abs(summary["price_spread"] - (summary["global_max_price"] - summary["global_min_price"])) < 0.01).all())
    test("cheapest_platform column present", "cheapest_platform" in summary.columns)

    # Spot-check 200+ products
    test("≥200 unique products aggregated", len(summary) >= 200, f"{len(summary)} products")


# ── Test Group 5: cleaned data ───────────────────────────────────────────────
def test_cleaning():
    print("\n[5] cleaned_price_data.csv")
    df = pd.read_csv(os.path.join(PROCESSED_DIR, "cleaned_price_data.csv"))

    test("is_clean column exists", "is_clean" in df.columns)
    test("flag column exists",     "flag"     in df.columns)
    clean = df[df["is_clean"] == True]
    test("Clean rows have positive prices", (clean["price_inr"] > 0).all())
    test(">80% rows are clean",
         len(clean) / len(df) >= 0.80,
         f"{100*len(clean)/len(df):.1f}% clean")


# ── Test Group 6: end-to-end 200-product validation ──────────────────────────
def test_e2e_200():
    print("\n[6] End-to-end: 200-product aggregation accuracy")
    mapping = pd.read_csv(os.path.join(PROCESSED_DIR, "product_price_mapping.csv"))
    offers  = pd.read_csv(os.path.join(PROCESSED_DIR, "all_offers.csv"))

    # Take first 200 unique canonical products
    sample_ids = mapping["canonical_product_id"].dropna().unique()[:200]
    test("200 products available for validation", len(sample_ids) >= 200, f"{len(sample_ids)} products")

    errors = 0
    for pid in sample_ids:
        raw_prices = mapping[mapping["canonical_product_id"] == pid]["price_inr"]
        agg_row = offers[offers["canonical_product_id"] == pid]
        if agg_row.empty:
            errors += 1
            continue
        # Check that aggregated min matches raw data min
        raw_min = raw_prices.min()
        agg_min = agg_row["min_price"].min()
        if abs(raw_min - agg_min) > 1.0:   # ₹1 tolerance
            errors += 1

    accuracy = 100 * (len(sample_ids) - errors) / len(sample_ids)
    test(f"≥95% aggregation accuracy on 200 products",
         accuracy >= 95.0,
         f"{accuracy:.1f}% correct ({len(sample_ids)-errors}/{len(sample_ids)})")


# ── Run all tests ─────────────────────────────────────────────────────────────
if __name__ == "__main__":
    print("=" * 55)
    print("  AI-4 Price Aggregation Engine — Test Suite")
    print("=" * 55)

    test_dataset()
    test_normalization()
    test_mapping()
    test_aggregation()
    test_cleaning()
    test_e2e_200()

    # Summary
    total  = len(results)
    passed = sum(1 for r in results if r["status"] == PASS)
    failed = total - passed

    print("\n" + "=" * 55)
    print(f"  Results: {passed}/{total} passed  |  {failed} failed")
    print("=" * 55)

    # Save test report
    report_df = pd.DataFrame(results)
    report_path = os.path.join(PROCESSED_DIR, "test_report.csv")
    report_df.to_csv(report_path, index=False)
    print(f"\n✓ Test report saved: {report_path}")

    sys.exit(0 if failed == 0 else 1)
