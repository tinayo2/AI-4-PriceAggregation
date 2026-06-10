# AI-4: Price Aggregation & Intelligence Engine

> **Role:** AI-4 | **Project:** BAE AI 7A  
> **Goal:** Aggregate product prices across multiple quick-commerce platforms (Blinkit, Zepto, Instamart, BigBasket) and expose them via a REST API.

---

## Final System Flow

```
Raw CSVs (4 platforms × 21 categories × 2,000 rows each = 168,000 rows)
    → Normalize prices & quantities
        → Map to canonical product_id
            → Aggregate all seller offers
                → Validate & clean
                    → /get-prices API
```

---

## Project Structure

```
price_engine/
├── data/
│   ├── raw/                   ← original scraped CSVs (84 files, 168,000 rows)
│   └── processed/             ← pipeline outputs (generated)
├── src/
│   ├── 01_collect_and_audit.py   ← Week 1-2: combine + audit
│   ├── 02_normalize.py           ← Week 3:   price & quantity normalization
│   ├── 03_map_products.py        ← Week 4:   canonical product mapping
│   ├── 04_aggregate.py           ← Week 5:   multi-seller aggregation
│   ├── 05_validate_clean.py      ← Week 6:   outlier detection & cleaning
│   └── api.py                    ← Week 7:   FastAPI /get-prices endpoint
├── tests/
│   └── test_pipeline.py          ← Week 8:   200+ product test suite
├── requirements.txt
└── README.md
```

---

## Platforms & Data

| Platform  | Categories | Rows per Category | Total |
|-----------|------------|-------------------|-------|
| BigBasket | 21         | 2,000             | 42,000 |
| Blinkit   | 21         | 2,000             | 42,000 |
| Instamart | 21         | 2,000             | 42,000 |
| Zepto     | 21         | 2,000             | 42,000 |
| **Total** |            |                   | **168,000** |

### Categories (21 per platform)
Baby Care, Baby Kids Expanded, Beverages Detailed, Cosmetics, Dairy & Bakery, Electronics Quick, Fruits & Vegetables, Hair Care, Health Expanded, Health & Wellness, Home Living, Household, Meat Seafood & Frozen, Men's Grooming, Oral Care, Personal Care, Pet Care, Pooja & Festive, Snacks & Beverages, Stationery & Office, Women's Hygiene

---

## Setup

```bash
pip install -r requirements.txt
```

---

## Running the Pipeline (in order)

```bash
# Week 1-2: Combine all CSVs and audit data quality
python src/01_collect_and_audit.py

# Week 3: Normalize prices and parse quantities
python src/02_normalize.py

# Week 4: Map to canonical product IDs
python src/03_map_products.py

# Week 5: Aggregate all seller prices per product
python src/04_aggregate.py

# Week 6: Detect and flag outliers
python src/05_validate_clean.py

# Week 8: Run the test suite
python tests/test_pipeline.py
```

---

## Running the API (Week 7)

```bash
cd src
uvicorn api:app --reload
```

API will be live at `http://localhost:8000`

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/get-prices` | Get all seller offers for a product |
| `GET`  | `/search` | Search catalog by name/brand/category |
| `GET`  | `/categories` | List all categories |
| `GET`  | `/platforms` | List all platforms |
| `GET`  | `/health` | Health check |
| `GET`  | `/docs` | Interactive API docs (Swagger) |

### Example — Get Prices

```bash
curl -X POST http://localhost:8000/get-prices \
     -H "Content-Type: application/json" \
     -d '{"product_id": "PROD-A1B2C3D4"}'
```

**Response:**
```json
{
  "product_id": "PROD-A1B2C3D4",
  "product_name": "Dabur Baby Lotion",
  "brand": "Dabur",
  "category": "Baby Care",
  "quantity": "200.0 ml",
  "cheapest_platform": "Zepto",
  "cheapest_price": 75.0,
  "offers": [
    { "store_id": "Zepto",     "city": "Bangalore", "price": 75.0,  "min_price": 75.0,  "max_price": 944.0  },
    { "store_id": "Blinkit",   "city": "Bangalore", "price": 134.0, "min_price": 134.0, "max_price": 799.0  },
    { "store_id": "Instamart", "city": "Bangalore", "price": 429.0, "min_price": 429.0, "max_price": 738.0  }
  ]
}
```

### Example — Search Products

```bash
curl "http://localhost:8000/search?name=dabur&category=Baby+Care&limit=5"
```

---

## Pipeline Outputs

| File | Description |
|------|-------------|
| `data/processed/price_dataset.csv` | All 168,000 rows combined |
| `data/processed/pricing_issues_doc.md` | Data quality audit report |
| `data/processed/normalized_price_data.csv` | Cleaned + parsed quantities + sku_key |
| `data/processed/product_catalog.csv` | One row per unique product |
| `data/processed/product_price_mapping.csv` | Each row mapped to canonical_product_id |
| `data/processed/aggregated_price_output.csv` | Min/max/avg price per product |
| `data/processed/all_offers.csv` | All platform offers per product |
| `data/processed/cleaned_price_data.csv` | With outlier flags |
| `data/processed/test_report.csv` | Test results for 200+ products |

---

## Key Design Decisions

**Canonical Product ID:** Since each platform uses its own ID namespace (`BB-BAB-00001`, `BLK-BAB-00001` etc.), a cross-platform `canonical_product_id` is generated using an MD5 hash of the composite SKU key: `product_name + brand + qty_value + qty_unit`. This ensures deterministic, reproducible IDs without requiring AI-1 integration.

**SKU Key for Matching:** Products are matched across platforms by `(product_name | brand | qty_value + qty_unit)` rather than by name alone, since the same product name can refer to different pack sizes.

**Price per Base Unit:** Each row includes `price_per_base_unit` (₹/g or ₹/ml) so users can make fair comparisons across different pack sizes.

---

## Success Criteria (Day 60 targets)

| Metric | Target | Status |
|--------|--------|--------|
| Prices aggregated across sellers | ✓ | Done |
| Mapping accuracy to product_id | ≥ 95% | See test_report.csv |
| Clean structured output | ✓ | Done |
| `/get-prices` API live | ✓ | Week 7 |
| Test suite (200+ products) | ✓ | Week 8 |
