"""
Week 1-2 Deliverable: Data Collection & Audit
AI-4 Price Aggregation Engine
Combines all platform CSVs into price_dataset.csv and generates pricing_issues_doc.
"""

import pandas as pd
import glob
import os
import json
from datetime import datetime

RAW_DIR = os.path.join(os.path.dirname(__file__), "../data/raw")
PROCESSED_DIR = os.path.join(os.path.dirname(__file__), "../data/processed")

def load_all_sources(raw_dir):
    dfs = []
    for f in sorted(glob.glob(os.path.join(raw_dir, "*.csv"))):
        df = pd.read_csv(f)
        df["source_file"] = os.path.basename(f)
        dfs.append(df)
        print(f"  Loaded {os.path.basename(f)}: {len(df)} rows")
    combined = pd.concat(dfs, ignore_index=True)
    print(f"\nTotal rows loaded: {len(combined)}")
    return combined


def fix_missing_product_ids(df):
    """Zepto cosmetics 10k file was scraped without product_ids — assign placeholders."""
    mask = df["product_id"].isnull()
    n = mask.sum()
    if n > 0:
        df.loc[mask, "product_id"] = [f"ZPT-COS-{str(i).zfill(5)}" for i in range(n)]
        print(f"  Assigned {n} placeholder product_ids (ZPT-COS-XXXXX)")
    return df


def audit(df):
    issues = {}

    # 1. Missing product_ids
    issues["missing_product_ids"] = {
        "count": int(df["product_id"].isnull().sum()),
        "source": "zepto_cosmetics_10000_rows.csv",
        "severity": "CRITICAL"
    }

    # 2. Platform coverage gaps
    coverage = df.groupby(["platform", "category"]).size().unstack(fill_value=0)
    issues["coverage_matrix"] = coverage.to_dict()
    missing_combos = []
    for plat in coverage.index:
        for cat in coverage.columns:
            if coverage.loc[plat, cat] == 0:
                missing_combos.append(f"{plat} × {cat}")
    issues["coverage_gaps"] = missing_combos

    # 3. Price outliers per category
    outlier_summary = {}
    for cat in df["category"].unique():
        sub = df[df["category"] == cat]["price_inr"]
        Q1, Q3 = sub.quantile(0.25), sub.quantile(0.75)
        IQR = Q3 - Q1
        low, high = Q1 - 1.5 * IQR, Q3 + 1.5 * IQR
        outliers = df[(df["category"] == cat) & ((df["price_inr"] < low) | (df["price_inr"] > high))]
        outlier_summary[cat] = {
            "outlier_count": int(len(outliers)),
            "iqr_lower": round(max(0, low), 2),
            "iqr_upper": round(high, 2),
            "actual_min": round(float(sub.min()), 2),
            "actual_max": round(float(sub.max()), 2),
        }
    issues["price_outliers_by_category"] = outlier_summary

    # 4. Cross-platform price variance
    cross = df.groupby(["product_name", "quantity"])["price_inr"].agg(["min", "max", "count"]).reset_index()
    cross["range"] = cross["max"] - cross["min"]
    high_var = cross[cross["range"] > 500]
    issues["high_price_variance"] = {
        "cases_over_500_inr_range": int(len(high_var)),
        "note": "Same product+quantity with >₹500 price spread across platforms"
    }

    # 5. Non-numeric prices
    non_numeric = df[pd.to_numeric(df["price_inr"], errors="coerce").isnull()]
    issues["non_numeric_prices"] = {"count": int(len(non_numeric))}

    # 6. Null counts per column
    issues["null_counts"] = df.isnull().sum().to_dict()

    return issues


def save_price_dataset(df, out_dir):
    path = os.path.join(out_dir, "price_dataset.csv")
    cols = ["product_id", "product_name", "brand", "category",
            "price_inr", "quantity", "platform", "city", "scraped_at", "source_file"]
    df[cols].to_csv(path, index=False)
    print(f"  Saved: {path} ({len(df)} rows)")
    return path


def save_issues_report(issues, out_dir):
    path = os.path.join(out_dir, "pricing_issues_doc.json")
    with open(path, "w") as f:
        json.dump(issues, f, indent=2)
    print(f"  Saved: {path}")

    # Also save a human-readable markdown summary
    md_path = os.path.join(out_dir, "pricing_issues_doc.md")
    lines = [
        "# Pricing Issues Report",
        f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"Total rows: {issues.get('total_rows', 'N/A')}",
        "",
        "## 1. Missing Product IDs",
        f"- Count: {issues['missing_product_ids']['count']}",
        f"- Source: {issues['missing_product_ids']['source']}",
        f"- Severity: {issues['missing_product_ids']['severity']}",
        "",
        "## 2. Coverage Gaps",
    ]
    for gap in issues.get("coverage_gaps", []):
        lines.append(f"- {gap}: 0 rows")
    lines += [
        "",
        "## 3. Price Outliers by Category",
    ]
    for cat, v in issues["price_outliers_by_category"].items():
        lines.append(f"- {cat}: {v['outlier_count']} outliers | range ₹{v['iqr_lower']}–₹{v['iqr_upper']}")
    lines += [
        "",
        "## 4. Cross-Platform Price Variance",
        f"- {issues['high_price_variance']['cases_over_500_inr_range']} product+quantity combos with >₹500 price spread",
        "",
        "## 5. Non-Numeric Prices",
        f"- {issues['non_numeric_prices']['count']} rows with non-numeric price_inr",
        "",
        "## 6. Null Counts Per Column",
    ]
    for col, n in issues["null_counts"].items():
        if n > 0:
            lines.append(f"- {col}: {n} nulls")

    with open(md_path, "w") as f:
        f.write("\n".join(lines))
    print(f"  Saved: {md_path}")


if __name__ == "__main__":
    print("=== Week 1-2: Data Collection & Audit ===\n")
    os.makedirs(PROCESSED_DIR, exist_ok=True)

    print("Loading source files...")
    df = load_all_sources(RAW_DIR)

    print("\nFixing missing product_ids...")
    df = fix_missing_product_ids(df)

    print("\nRunning audit...")
    issues = audit(df)
    issues["total_rows"] = len(df)
    for k, v in issues.items():
        if k not in ("coverage_matrix", "null_counts", "price_outliers_by_category"):
            print(f"  {k}: {v}")

    print("\nSaving outputs...")
    save_price_dataset(df, PROCESSED_DIR)
    save_issues_report(issues, PROCESSED_DIR)

    print("\n✓ Week 1-2 complete.")
