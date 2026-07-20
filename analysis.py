"""
Bengaluru House Price Analysis
================================
Python + Data Science Course Project

This script:
  1. Loads the real Kaggle Bengaluru House Data CSV
  2. Cleans and preprocesses with pandas
  3. Removes outliers
  4. Aggregates statistics for the dashboard
  5. Exports house_data.json

Run:
    pip install pandas numpy scikit-learn
    python analysis.py
"""

import json
import numpy as np
import pandas as pd
import os
import sys

CSV_FILE = "Bengaluru_House_Data.csv"

# ── FALLBACK: synthetic data when CSV is absent ──────────────────────────────
def generate_synthetic():
    print("⚠   Bengaluru_House_Data.csv not found.")
    print("    Download from: https://www.kaggle.com/datasets/amitabhajoy/bengaluru-house-price-data")
    print("    Using synthetic data so the dashboard still runs.\n")
    import random
    random.seed(42)

    LOCATIONS = {
        "Whitefield":      {"base": 6800,  "w": 120},
        "Koramangala":     {"base": 9500,  "w": 95},
        "Indiranagar":     {"base": 10200, "w": 80},
        "HSR Layout":      {"base": 8900,  "w": 100},
        "Electronic City": {"base": 5200,  "w": 130},
        "Marathahalli":    {"base": 6100,  "w": 110},
        "JP Nagar":        {"base": 7400,  "w": 90},
        "Sarjapur Road":   {"base": 6500,  "w": 115},
        "Hebbal":          {"base": 7800,  "w": 85},
        "Yelahanka":       {"base": 5600,  "w": 70},
        "Bannerghatta Rd": {"base": 6200,  "w": 75},
        "Rajajinagar":     {"base": 8600,  "w": 65},
        "Malleshwaram":    {"base": 9100,  "w": 60},
        "Jayanagar":       {"base": 9800,  "w": 70},
        "BTM Layout":      {"base": 7600,  "w": 88},
    }
    BHK_OPTIONS = [1, 2, 3, 4, 5]
    BHK_WEIGHTS = [0.08, 0.35, 0.38, 0.14, 0.05]
    BATH_MAP    = {1: 1, 2: 2, 3: 2, 4: 3, 5: 4}
    SOC_TYPES   = ["Gated Community", "Apartment Complex", "Villa",
                   "Independent House", "Builder Floor"]

    rows = []
    for i in range(420):
        loc  = random.choices(list(LOCATIONS.keys()),
                              weights=[v["w"] for v in LOCATIONS.values()])[0]
        base = LOCATIONS[loc]["base"]
        bhk  = random.choices(BHK_OPTIONS, weights=BHK_WEIGHTS)[0]
        sqft = int(max(300, min(random.gauss(bhk * 560, bhk * 80), 7000)))
        age  = random.randint(0, 22)
        ppsf = base * random.uniform(0.82, 1.22) * (1 - age * 0.008)
        price = round(max(18, ppsf * sqft / 1e5), 2)
        rows.append({
            "location": loc,
            "bhk": bhk,
            "sqft": sqft,
            "bath": BATH_MAP[bhk] + (1 if random.random() < 0.15 else 0),
            "age": age,
            "society_type": random.choice(SOC_TYPES),
            "price": price,
            "price_per_sqft": round(price * 1e5 / sqft, 0),
        })
    return pd.DataFrame(rows), False   # False = not real data


# ── LOAD ─────────────────────────────────────────────────────────────────────
def load_and_clean():
    if not os.path.exists(CSV_FILE):
        return generate_synthetic()

    print(f"📂  Loading {CSV_FILE} …")
    df = pd.read_csv(CSV_FILE)
    print(f"    Raw shape : {df.shape}")
    print(f"    Columns   : {list(df.columns)}\n")

    # ── CLEAN ─────────────────────────────────────────────────────────────
    df.drop(columns=["society", "availability"], errors="ignore", inplace=True)

    # BHK: "2 BHK" → 2
    df["bhk"] = (
        df["size"]
        .str.extract(r"(\d+)")
        .astype(float)
        .fillna(df.get("bhk", np.nan))
    )

    # sqft: handle ranges like "1200 - 1500" and Sq. Meter / Sq. Yards
    def parse_sqft(val):
        val = str(val).strip()
        if "-" in val:
            parts = val.split("-")
            try:
                return (float(parts[0]) + float(parts[1])) / 2
            except ValueError:
                return np.nan
        try:
            return float(val)
        except ValueError:
            return np.nan

    df["sqft"] = df["total_sqft"].apply(parse_sqft)

    # bathrooms → numeric
    df["bath"] = pd.to_numeric(df["bath"], errors="coerce")

    # price is already in Lakhs in the Kaggle CSV
    df["price"] = pd.to_numeric(df["price"], errors="coerce")

    # Drop rows with essential nulls
    df.dropna(subset=["bhk", "sqft", "bath", "price", "location"], inplace=True)

    # Reasonable bounds
    df = df[(df["sqft"] >= 100) & (df["sqft"] <= 30000)]
    df = df[(df["price"] >= 5) & (df["price"] <= 5000)]
    df = df[(df["bhk"] >= 1) & (df["bhk"] <= 16)]

    # Derived feature
    df["price_per_sqft"] = round(df["price"] * 1e5 / df["sqft"], 0)

    # Remove extreme outliers (top 1 %)
    p99 = df["price_per_sqft"].quantile(0.99)
    p01 = df["price_per_sqft"].quantile(0.01)
    df = df[(df["price_per_sqft"] >= p01) & (df["price_per_sqft"] <= p99)]

    # Trim rare locations (keep top 40 by count for readable charts)
    top_locs = df["location"].value_counts().head(40).index
    df = df[df["location"].isin(top_locs)]

    df["bhk"]  = df["bhk"].astype(int)
    df["bath"] = df["bath"].astype(int)
    df["society_type"] = df.get("society_type", pd.Series(["Apartment"] * len(df), index=df.index))
    if "society_type" not in df.columns:
        df["society_type"] = "Apartment"

    df.reset_index(drop=True, inplace=True)
    print(f"    Clean shape : {df.shape}")
    print(f"    Locations   : {df['location'].nunique()}\n")
    return df, True   # True = real data


# ── AGGREGATE ────────────────────────────────────────────────────────────────
def aggregate(df):
    # Location stats
    loc_grp = df.groupby("location").agg(
        avg_price=("price", "mean"),
        median_price=("price", "median"),
        avg_ppsf=("price_per_sqft", "mean"),
        count=("price", "count"),
    ).reset_index()
    loc_grp["avg_price"]    = loc_grp["avg_price"].round(2)
    loc_grp["median_price"] = loc_grp["median_price"].round(2)
    loc_grp["avg_ppsf"]     = loc_grp["avg_ppsf"].round(0)
    location_stats = loc_grp.sort_values("avg_price", ascending=False).to_dict("records")

    # BHK stats
    bhk_grp = df.groupby("bhk").agg(
        count=("price", "count"),
        avg_price=("price", "mean"),
    ).reset_index()
    bhk_grp["avg_price"] = bhk_grp["avg_price"].round(2)
    bhk_stats = bhk_grp.sort_values("bhk").to_dict("records")

    # Size bucket stats
    buckets = [(0, 600), (600, 900), (900, 1200),
               (1200, 1600), (1600, 2500), (2500, 99999)]
    size_rows = []
    for lo, hi in buckets:
        sub = df[(df["sqft"] >= lo) & (df["sqft"] < hi)]
        if len(sub) == 0:
            continue
        label = f"{lo}–{hi if hi < 99999 else '2500+'} sqft"
        size_rows.append({
            "range":     label,
            "avg_price": round(sub["price"].mean(), 2),
            "count":     len(sub),
        })
    size_stats = size_rows

    # Bath stats
    bath_grp = df.groupby("bath").agg(
        count=("price", "count"),
        avg_price=("price", "mean"),
    ).reset_index()
    bath_grp["avg_price"] = bath_grp["avg_price"].round(2)
    bath_stats = bath_grp.sort_values("bath").to_dict("records")

    # Price range distribution (histogram buckets)
    price_bins  = [0, 25, 50, 75, 100, 150, 200, 300, 500, 99999]
    price_labels = ["<25L","25–50L","50–75L","75–100L",
                    "100–150L","150–200L","200–300L","300–500L","500L+"]
    price_dist = []
    for i, (lo, hi) in enumerate(zip(price_bins, price_bins[1:])):
        cnt = int(((df["price"] >= lo) & (df["price"] < hi)).sum())
        price_dist.append({"range": price_labels[i], "count": cnt})

    # Society type breakdown
    if df["society_type"].nunique() > 1:
        soc_grp = df.groupby("society_type").agg(
            count=("price", "count"),
            avg_price=("price", "mean"),
        ).reset_index()
        soc_grp["avg_price"] = soc_grp["avg_price"].round(2)
        society_stats = soc_grp.to_dict("records")
    else:
        society_stats = []

    # KPI summary
    all_prices = df["price"].tolist()
    summary = {
        "total_listings": len(df),
        "avg_price":      round(df["price"].mean(), 2),
        "median_price":   round(df["price"].median(), 2),
        "min_price":      round(df["price"].min(), 2),
        "max_price":      round(df["price"].max(), 2),
        "avg_ppsf":       round(df["price_per_sqft"].mean(), 0),
        "locations":      df["location"].nunique(),
        "avg_bhk":        round(df["bhk"].mean(), 1),
    }

    return summary, location_stats, bhk_stats, size_stats, bath_stats, price_dist, society_stats


# ── LISTINGS ─────────────────────────────────────────────────────────────────
def build_listings(df, n=500):
    cols = ["location", "bhk", "sqft", "bath", "society_type", "price", "price_per_sqft"]
    sample = df[cols].head(n).copy()
    sample.insert(0, "id", range(1, len(sample) + 1))
    sample["price"]          = sample["price"].round(2)
    sample["price_per_sqft"] = sample["price_per_sqft"].astype(int)
    sample["sqft"]           = sample["sqft"].astype(int)
    return sample.to_dict("records")


# ── MAIN ─────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    df, is_real = load_and_clean()

    summary, loc_stats, bhk_stats, size_stats, bath_stats, price_dist, soc_stats = aggregate(df)

    output = {
        "meta":           {"real_data": is_real, "source": CSV_FILE if is_real else "synthetic"},
        "summary":        summary,
        "location_stats": loc_stats,
        "bhk_stats":      bhk_stats,
        "size_stats":     size_stats,
        "bath_stats":     bath_stats,
        "price_dist":     price_dist,
        "society_stats":  soc_stats,
        "listings":       build_listings(df),
    }

    with open("house_data.json", "w") as f:
        json.dump(output, f, indent=2)

    tag = "✅  Real Kaggle data" if is_real else "🟡  Synthetic data"
    print(f"{tag}")
    print(f"    house_data.json written — {summary['total_listings']} listings "
          f"across {summary['locations']} locations")
    print(f"    Avg price  : ₹{summary['avg_price']} L")
    print(f"    Median     : ₹{summary['median_price']} L")
    print(f"    Avg ₹/sqft : ₹{int(summary['avg_ppsf'])}")
