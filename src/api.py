"""
Week 7 Deliverable: /get-prices API
AI-4 Price Aggregation Engine

Run:  uvicorn api:app --reload
Test: curl -X POST http://localhost:8000/get-prices \
          -H "Content-Type: application/json" \
          -d '{"product_id": "PROD-XXXXXXXX"}'
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import pandas as pd
import os

app = FastAPI(
    title="Price Aggregation API",
    description="AI-4: Returns all seller offers for a given canonical product_id",
    version="1.0.0",
)

# ── Data loading ─────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROCESSED_DIR = os.path.join(BASE_DIR, "../data/processed")
OFFERS_PATH = os.path.join(PROCESSED_DIR, "all_offers.csv")
CATALOG_PATH = os.path.join(PROCESSED_DIR, "product_catalog.csv")
CLEANED_PATH = os.path.join(PROCESSED_DIR, "cleaned_price_data.csv")

_offers_df: Optional[pd.DataFrame] = None
_catalog_df: Optional[pd.DataFrame] = None
_cleaned_df: Optional[pd.DataFrame] = None


def _load():
    global _offers_df, _catalog_df, _cleaned_df
    if _offers_df is None:
        _offers_df = pd.read_csv(OFFERS_PATH)
    if _catalog_df is None:
        _catalog_df = pd.read_csv(CATALOG_PATH)
    if _cleaned_df is None:
        _cleaned_df = pd.read_csv(CLEANED_PATH)


@app.on_event("startup")
def startup():
    _load()
    print(f"Loaded {len(_offers_df)} offer rows, {len(_catalog_df)} catalog products")


# ── Schemas ───────────────────────────────────────────────────────────────────
class PriceRequest(BaseModel):
    product_id: str


class Offer(BaseModel):
    store_id: str       # platform name acts as store_id
    city: str
    price: float
    min_price: float
    max_price: float
    avg_price: float
    offer_count: int


class PriceResponse(BaseModel):
    product_id: str
    product_name: str
    brand: str
    category: str
    quantity: str
    cheapest_platform: str
    cheapest_price: float
    offers: List[Offer]


class SearchResult(BaseModel):
    canonical_product_id: str
    product_name: str
    brand: str
    category: str
    platform_count: int
    global_min_price: float
    global_max_price: float


# ── Endpoints ─────────────────────────────────────────────────────────────────
@app.post("/get-prices", response_model=PriceResponse)
def get_prices(req: PriceRequest):
    """
    Given a canonical product_id, return all platform offers with prices.

    Input:  { "product_id": "PROD-XXXXXXXX" }
    Output: { "offers": [ { "store_id": "...", "price": ... } ] }
    """
    _load()
    pid = req.product_id.strip()

    # Lookup in catalog
    cat_row = _catalog_df[_catalog_df["canonical_product_id"] == pid]
    if cat_row.empty:
        raise HTTPException(status_code=404, detail=f"product_id '{pid}' not found")
    meta = cat_row.iloc[0]

    # Get all offers
    offer_rows = _offers_df[_offers_df["canonical_product_id"] == pid]
    if offer_rows.empty:
        raise HTTPException(status_code=404, detail=f"No offers found for '{pid}'")

    offers = []
    for _, row in offer_rows.iterrows():
        offers.append(Offer(
            store_id=row["platform"],
            city=row["city"],
            price=float(row["min_price"]),
            min_price=float(row["min_price"]),
            max_price=float(row["max_price"]),
            avg_price=float(row["avg_price"]),
            offer_count=int(row["offer_count"]),
        ))

    # Sort cheapest first
    offers.sort(key=lambda o: o.price)
    cheapest = offers[0]
    qty = f"{meta['qty_value']} {meta['qty_unit']}" if pd.notna(meta.get("qty_value")) else "N/A"

    return PriceResponse(
        product_id=pid,
        product_name=meta["product_name"],
        brand=meta["brand"],
        category=meta["category"],
        quantity=qty,
        cheapest_platform=cheapest.store_id,
        cheapest_price=cheapest.price,
        offers=offers,
    )


@app.get("/search", response_model=List[SearchResult])
def search_products(name: str = "", brand: str = "", category: str = "", limit: int = 20):
    """
    Search the product catalog by name, brand, or category.
    """
    _load()
    df = _catalog_df.copy()
    if name:
        df = df[df["product_name"].str.lower().str.contains(name.lower(), na=False)]
    if brand:
        df = df[df["brand"].str.lower().str.contains(brand.lower(), na=False)]
    if category:
        df = df[df["category"].str.lower().str.contains(category.lower(), na=False)]
    df = df.head(limit)
    if df.empty:
        return []
    results = []
    for _, row in df.iterrows():
        # Get price range from offers
        prow = _offers_df[_offers_df["canonical_product_id"] == row["canonical_product_id"]]
        gmin = float(prow["min_price"].min()) if not prow.empty else 0.0
        gmax = float(prow["max_price"].max()) if not prow.empty else 0.0
        results.append(SearchResult(
            canonical_product_id=row["canonical_product_id"],
            product_name=row["product_name"],
            brand=row["brand"],
            category=row["category"],
            platform_count=int(row["platform_count"]),
            global_min_price=gmin,
            global_max_price=gmax,
        ))
    return results


@app.get("/categories")
def list_categories():
    _load()
    return {"categories": sorted(_catalog_df["category"].dropna().unique().tolist())}


@app.get("/platforms")
def list_platforms():
    _load()
    return {"platforms": sorted(_offers_df["platform"].dropna().unique().tolist())}


@app.get("/health")
def health():
    _load()
    return {
        "status": "ok",
        "catalog_products": len(_catalog_df),
        "total_offers": len(_offers_df),
    }
