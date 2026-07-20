"""
Bengaluru House Price — ML Model
=================================
Python + Data Science Course Project

Trains a Linear Regression model to predict house prices.
Run AFTER analysis.py so house_data.json exists.

    pip install pandas numpy scikit-learn
    python model.py
"""

import json
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import r2_score, mean_absolute_error, mean_squared_error
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
import os

# ── Load data ─────────────────────────────────────────────────────────────────
CSV_FILE = "Bengaluru_House_Data.csv"

def load_df():
    if not os.path.exists(CSV_FILE):
        # Fall back to house_data.json listings
        if os.path.exists("house_data.json"):
            with open("house_data.json") as f:
                data = json.load(f)
            df = pd.DataFrame(data["listings"])
            print("⚠   Using house_data.json listings (run analysis.py first for best results)")
            return df
        raise FileNotFoundError("Neither CSV nor house_data.json found. Run analysis.py first.")

    df = pd.read_csv(CSV_FILE)

    # Minimal cleaning needed for model
    df["bhk"] = df["size"].str.extract(r"(\d+)").astype(float)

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
    df["bath"] = pd.to_numeric(df["bath"], errors="coerce")
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df.dropna(subset=["bhk", "sqft", "bath", "price", "location"], inplace=True)

    df = df[(df["sqft"] >= 100) & (df["sqft"] <= 30000)]
    df = df[(df["price"] >= 5) & (df["price"] <= 5000)]
    df["price_per_sqft"] = df["price"] * 1e5 / df["sqft"]
    p99 = df["price_per_sqft"].quantile(0.99)
    p01 = df["price_per_sqft"].quantile(0.01)
    df = df[(df["price_per_sqft"] >= p01) & (df["price_per_sqft"] <= p99)]

    # Keep top 30 locations for one-hot encoding manageability
    top_locs = df["location"].value_counts().head(30).index
    df["location"] = df["location"].where(df["location"].isin(top_locs), "Other")

    df["bhk"]  = df["bhk"].astype(int)
    df["bath"] = df["bath"].astype(int)
    return df


# ── Feature engineering ───────────────────────────────────────────────────────
def engineer_features(df):
    df = df.copy()
    df["sqft_per_bhk"] = df["sqft"] / df["bhk"].replace(0, 1)
    df["bath_per_bhk"]  = df["bath"] / df["bhk"].replace(0, 1)
    df["is_premium"]    = ((df["bath"] > df["bhk"]).astype(int))
    return df


# ── Build pipeline ────────────────────────────────────────────────────────────
def build_pipeline(df):
    num_features = ["sqft", "bhk", "bath", "sqft_per_bhk", "bath_per_bhk", "is_premium"]
    cat_features = ["location"]

    available_num = [c for c in num_features if c in df.columns]

    preprocessor = ColumnTransformer(transformers=[
        ("num", StandardScaler(), available_num),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_features),
    ])

    pipeline = Pipeline([
        ("prep",  preprocessor),
        ("model", Ridge(alpha=10.0)),
    ])
    return pipeline, available_num + cat_features


# ── Train & evaluate ──────────────────────────────────────────────────────────
def train_and_evaluate(df):
    df = engineer_features(df)

    target = "price"
    pipeline, feature_cols = build_pipeline(df)

    X = df[["sqft", "bhk", "bath", "sqft_per_bhk", "bath_per_bhk", "is_premium", "location"]]
    y = df[target]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)

    r2  = r2_score(y_test, y_pred)
    mae = mean_absolute_error(y_test, y_pred)
    rmse = mean_squared_error(y_test, y_pred) ** 0.5

    # Cross-validation
    cv_scores = cross_val_score(pipeline, X, y, cv=5, scoring="r2")

    print("=" * 50)
    print("  MODEL EVALUATION — Ridge Regression")
    print("=" * 50)
    print(f"  R²  (test)      : {r2:.4f}  ({r2*100:.1f}% variance explained)")
    print(f"  MAE (test)      : ₹{mae:.2f} Lakhs")
    print(f"  RMSE (test)     : ₹{rmse:.2f} Lakhs")
    print(f"  CV R² (5-fold)  : {cv_scores.mean():.4f} ± {cv_scores.std():.4f}")
    print()

    # Sample predictions
    print("  SAMPLE PREDICTIONS vs ACTUAL")
    print(f"  {'Actual':>10}  {'Predicted':>10}  {'Error':>8}")
    print("  " + "-" * 35)
    for actual, pred in zip(y_test[:10].values, y_pred[:10]):
        err = pred - actual
        print(f"  ₹{actual:>8.2f}L  ₹{pred:>8.2f}L  {err:>+8.2f}L")
    print()

    # Save model results for dashboard
    results = {
        "r2":        round(r2, 4),
        "mae":       round(mae, 2),
        "rmse":      round(rmse, 2),
        "cv_mean":   round(float(cv_scores.mean()), 4),
        "cv_std":    round(float(cv_scores.std()), 4),
        "n_train":   len(X_train),
        "n_test":    len(X_test),
        "algorithm": "Ridge Regression",
    }

    with open("model_results.json", "w") as f:
        json.dump(results, f, indent=2)

    print("  model_results.json saved.")
    return pipeline, results


# ── Predict helper ────────────────────────────────────────────────────────────
def predict_price(pipeline, location, bhk, sqft, bath):
    """Predict price for a single listing."""
    sqft_per_bhk = sqft / max(bhk, 1)
    bath_per_bhk = bath / max(bhk, 1)
    is_premium   = int(bath > bhk)
    row = pd.DataFrame([{
        "sqft": sqft, "bhk": bhk, "bath": bath,
        "sqft_per_bhk": sqft_per_bhk, "bath_per_bhk": bath_per_bhk,
        "is_premium": is_premium, "location": location,
    }])
    price = pipeline.predict(row)[0]
    return round(max(5, price), 2)


# ── Main ───────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    df = load_df()
    print(f"✅  Loaded {len(df)} listings\n")
    pipeline, results = train_and_evaluate(df)

    # Demo predictions
    print("  DEMO PREDICTIONS")
    demos = [
        ("Koramangala", 3, 1500, 2),
        ("Electronic City", 2, 900, 2),
        ("Indiranagar", 4, 2500, 3),
        ("Whitefield", 2, 1100, 2),
    ]
    print(f"  {'Location':<20} {'BHK':>4} {'sqft':>6} {'Bath':>5} {'Predicted':>12}")
    print("  " + "-" * 55)
    for loc, bhk, sqft, bath in demos:
        p = predict_price(pipeline, loc, bhk, sqft, bath)
        print(f"  {loc:<20} {bhk:>4} {sqft:>6} {bath:>5}   ₹{p:>8.2f} L")
