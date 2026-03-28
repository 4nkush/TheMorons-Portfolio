"""
Transaction Anomaly Detection Pipeline
========================================

End-to-end ML pipeline: synthetic data generation, feature engineering,
Isolation Forest training, evaluation, and structured JSON output.

Author: CASHMO Portfolio Sample
"""

import json
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Tuple
from dataclasses import dataclass, asdict

# ─── Configuration ───────────────────────────────────────────────
SEED = 42
NUM_TRANSACTIONS = 10_000
NUM_INJECTED_ANOMALIES = 200
CONTAMINATION_RATE = 0.02
N_ESTIMATORS = 200

MERCHANT_CATEGORIES = [
    "grocery", "restaurant", "electronics", "clothing",
    "fuel", "travel", "entertainment", "healthcare",
]

# Normal transaction profiles per category (mean_amount, std_amount)
CATEGORY_PROFILES = {
    "grocery":       (45.0,  25.0),
    "restaurant":    (32.0,  18.0),
    "electronics":   (150.0, 120.0),
    "clothing":      (75.0,  50.0),
    "fuel":          (55.0,  15.0),
    "travel":        (280.0, 200.0),
    "entertainment": (25.0,  15.0),
    "healthcare":    (90.0,  60.0),
}


# ─── Data Generation ────────────────────────────────────────────

def generate_transactions(n: int = NUM_TRANSACTIONS, seed: int = SEED) -> pd.DataFrame:
    """
    Generate realistic synthetic transaction data.

    Normal transactions follow time-of-day and category distributions.
    Anomalies are injected with unusual amounts, times, or velocity patterns.
    """
    rng = np.random.default_rng(seed)

    records = []
    base_date = datetime(2024, 1, 1)

    for i in range(n):
        # Timestamp: business hours weighted (most activity 9-21)
        day_offset = rng.integers(0, 90)
        hour = int(rng.choice(
            range(24),
            p=_business_hour_distribution(),
        ))
        minute = rng.integers(0, 60)
        timestamp = base_date + timedelta(days=int(day_offset), hours=hour, minutes=int(minute))

        # Category and amount
        category = rng.choice(MERCHANT_CATEGORIES, p=[0.25, 0.15, 0.08, 0.12, 0.15, 0.05, 0.10, 0.10])
        mean_amt, std_amt = CATEGORY_PROFILES[category]
        amount = max(1.0, rng.normal(mean_amt, std_amt))

        records.append({
            "transaction_id": f"TXN-2024-{i:05d}",
            "timestamp": timestamp,
            "amount": round(amount, 2),
            "merchant_category": category,
            "is_anomaly": False,
        })

    df = pd.DataFrame(records)

    # Inject anomalies
    df = _inject_anomalies(df, NUM_INJECTED_ANOMALIES, rng)

    return df.sort_values("timestamp").reset_index(drop=True)


def _business_hour_distribution() -> np.ndarray:
    """Probability distribution for transaction hours — peaks during business hours."""
    probs = np.array([
        0.005, 0.003, 0.002, 0.002, 0.003, 0.005,  # 0-5: very low
        0.01, 0.03, 0.06, 0.08, 0.09, 0.09,         # 6-11: morning ramp
        0.10, 0.09, 0.08, 0.07, 0.06, 0.05,          # 12-17: afternoon
        0.05, 0.04, 0.035, 0.025, 0.015, 0.008,      # 18-23: evening decline
    ])
    return probs / probs.sum()


def _inject_anomalies(df: pd.DataFrame, n_anomalies: int, rng) -> pd.DataFrame:
    """Inject realistic anomaly patterns into the dataset."""
    anomaly_indices = rng.choice(len(df), size=n_anomalies, replace=False)

    for idx in anomaly_indices:
        anomaly_type = rng.choice(["high_amount", "odd_hour", "velocity", "category_mismatch"])

        if anomaly_type == "high_amount":
            # Transaction 5-20x the category average
            category = df.loc[idx, "merchant_category"]
            mean_amt = CATEGORY_PROFILES[category][0]
            df.loc[idx, "amount"] = round(mean_amt * rng.uniform(5, 20), 2)

        elif anomaly_type == "odd_hour":
            # Transaction at 2-5 AM
            ts = df.loc[idx, "timestamp"]
            df.loc[idx, "timestamp"] = ts.replace(hour=int(rng.integers(2, 5)))

        elif anomaly_type == "velocity":
            # Burst of transactions — set multiple to same minute
            burst_size = min(4, len(df) - idx)
            ts = df.loc[idx, "timestamp"]
            for j in range(burst_size):
                if idx + j < len(df):
                    df.loc[idx + j, "timestamp"] = ts + timedelta(seconds=int(rng.integers(0, 120)))

        elif anomaly_type == "category_mismatch":
            # High amount in typically low-amount category
            df.loc[idx, "merchant_category"] = "grocery"
            df.loc[idx, "amount"] = round(rng.uniform(500, 2000), 2)

        df.loc[idx, "is_anomaly"] = True

    return df


# ─── Feature Engineering ────────────────────────────────────────

def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Extract features that capture transaction patterns:
    - Temporal: hour, day of week, is_weekend, is_night
    - Amount: raw, log, z-score within category
    - Velocity: transactions in last hour (simulated)
    - Category: one-hot encoded
    """
    features = pd.DataFrame(index=df.index)

    # Temporal features
    features["hour"] = df["timestamp"].dt.hour
    features["day_of_week"] = df["timestamp"].dt.dayofweek
    features["is_weekend"] = (features["day_of_week"] >= 5).astype(int)
    features["is_night"] = ((features["hour"] >= 23) | (features["hour"] <= 5)).astype(int)

    # Amount features
    features["amount"] = df["amount"]
    features["log_amount"] = np.log1p(df["amount"])

    # Z-score within category (how unusual is this amount for this type of purchase?)
    category_stats = df.groupby("merchant_category")["amount"].agg(["mean", "std"])
    features["amount_zscore"] = df.apply(
        lambda row: (row["amount"] - category_stats.loc[row["merchant_category"], "mean"])
                     / max(category_stats.loc[row["merchant_category"], "std"], 1),
        axis=1,
    )

    # Amount ratio to category mean
    features["amount_ratio"] = df.apply(
        lambda row: row["amount"] / max(category_stats.loc[row["merchant_category"], "mean"], 1),
        axis=1,
    )

    # Category encoding (one-hot)
    category_dummies = pd.get_dummies(df["merchant_category"], prefix="cat")
    features = pd.concat([features, category_dummies], axis=1)

    return features


# ─── Model Training & Scoring ───────────────────────────────────

def train_and_score(features: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
    """
    Train Isolation Forest and return anomaly scores + predictions.

    Using scikit-learn's IsolationForest:
    - contamination=0.02 (expect ~2% anomalies)
    - n_estimators=200 (more trees = more stable scores)
    """
    # Import here to keep the module importable without sklearn installed
    from sklearn.ensemble import IsolationForest
    from sklearn.preprocessing import StandardScaler

    # Scale features
    scaler = StandardScaler()
    X = scaler.fit_transform(features.values)

    # Train
    model = IsolationForest(
        n_estimators=N_ESTIMATORS,
        contamination=CONTAMINATION_RATE,
        random_state=SEED,
        n_jobs=-1,
    )
    predictions = model.fit_predict(X)  # 1 = normal, -1 = anomaly
    scores = model.decision_function(X)  # lower = more anomalous

    return scores, predictions


def evaluate(y_true: np.ndarray, y_pred: np.ndarray, scores: np.ndarray) -> dict:
    """Compute detection metrics."""
    from sklearn.metrics import precision_score, recall_score, f1_score, confusion_matrix

    # Convert to binary: 1 = anomaly, 0 = normal
    pred_binary = (y_pred == -1).astype(int)
    true_binary = y_true.astype(int)

    cm = confusion_matrix(true_binary, pred_binary)

    return {
        "precision": round(precision_score(true_binary, pred_binary, zero_division=0), 3),
        "recall": round(recall_score(true_binary, pred_binary, zero_division=0), 3),
        "f1_score": round(f1_score(true_binary, pred_binary, zero_division=0), 3),
        "true_positives": int(cm[1, 1]) if cm.shape == (2, 2) else 0,
        "false_positives": int(cm[0, 1]) if cm.shape == (2, 2) else 0,
        "false_negatives": int(cm[1, 0]) if cm.shape == (2, 2) else 0,
        "true_negatives": int(cm[0, 0]) if cm.shape == (2, 2) else 0,
        "total_flagged": int(pred_binary.sum()),
        "total_actual_anomalies": int(true_binary.sum()),
    }


# ─── Flag Explanation ────────────────────────────────────────────

def explain_anomaly(row: pd.Series, features_row: pd.Series) -> list:
    """Generate human-readable flags for why a transaction was flagged."""
    flags = []

    if features_row.get("is_night", 0) == 1:
        flags.append("unusual_hour")
    if features_row.get("amount_zscore", 0) > 3:
        flags.append("high_amount")
    if features_row.get("amount_ratio", 0) > 5:
        flags.append("extreme_amount_for_category")
    if features_row.get("is_weekend", 0) == 1 and features_row.get("is_night", 0) == 1:
        flags.append("weekend_night_activity")

    if not flags:
        flags.append("statistical_outlier")

    return flags


# ─── Output ──────────────────────────────────────────────────────

def build_results(
    df: pd.DataFrame,
    features: pd.DataFrame,
    scores: np.ndarray,
    predictions: np.ndarray,
) -> list:
    """Build structured results for detected anomalies."""
    results = []
    anomaly_mask = predictions == -1

    for idx in np.where(anomaly_mask)[0]:
        row = df.iloc[idx]
        feat_row = features.iloc[idx]

        # Convert score to confidence (normalise to 0-1 range)
        score = scores[idx]
        confidence = round(min(1.0, max(0.0, -score / 0.5)), 2)

        results.append({
            "transaction_id": row["transaction_id"],
            "timestamp": row["timestamp"].isoformat(),
            "amount": row["amount"],
            "merchant_category": row["merchant_category"],
            "anomaly_score": round(score, 4),
            "is_anomaly": True,
            "confidence": confidence,
            "flags": explain_anomaly(row, feat_row),
            "was_injected_anomaly": bool(row["is_anomaly"]),
        })

    # Sort by confidence (most suspicious first)
    results.sort(key=lambda x: x["confidence"], reverse=True)
    return results


# ─── Main Pipeline ───────────────────────────────────────────────

def main():
    print("=" * 60)
    print("Transaction Anomaly Detection Pipeline")
    print("=" * 60)

    # Step 1: Generate data
    print("\n[1] Generating synthetic transaction data...")
    df = generate_transactions()
    print(f"  → {len(df)} transactions over {(df['timestamp'].max() - df['timestamp'].min()).days} days")
    print(f"  → {df['is_anomaly'].sum()} injected anomalies ({df['is_anomaly'].mean()*100:.1f}%)")

    # Step 2: Feature engineering
    print("\n[2] Engineering features...")
    features = engineer_features(df)
    print(f"  → {features.shape[1]} features extracted")

    # Step 3: Train model
    print("\n[3] Training Isolation Forest...")
    scores, predictions = train_and_score(features)
    n_detected = (predictions == -1).sum()
    print(f"  → {n_detected} anomalies detected ({n_detected/len(df)*100:.1f}%)")

    # Step 4: Evaluate
    print("\n[4] Evaluating detection performance...")
    metrics = evaluate(df["is_anomaly"].values, predictions, scores)
    print(f"  → Precision: {metrics['precision']:.3f}")
    print(f"  → Recall:    {metrics['recall']:.3f}")
    print(f"  → F1 Score:  {metrics['f1_score']:.3f}")
    print(f"  → True Positives:  {metrics['true_positives']}")
    print(f"  → False Positives: {metrics['false_positives']}")

    # Step 5: Build and export results
    print("\n[5] Exporting results...")
    results = build_results(df, features, scores, predictions)

    output = {
        "pipeline_run": {
            "timestamp": datetime.now().isoformat(),
            "transactions_processed": len(df),
            "anomalies_detected": len(results),
            "model": "IsolationForest",
            "n_estimators": N_ESTIMATORS,
            "contamination": CONTAMINATION_RATE,
        },
        "metrics": metrics,
        "detected_anomalies": results[:20],  # top 20 for sample output
    }

    with open("sample_results.json", "w") as f:
        json.dump(output, f, indent=2)
    print(f"  → Exported top {min(20, len(results))} anomalies to sample_results.json")

    # Show top 5
    print(f"\n{'─' * 40}")
    print("Top 5 Suspicious Transactions:")
    for r in results[:5]:
        print(f"  {r['transaction_id']} | £{r['amount']:>8.2f} | {r['merchant_category']:>14} | "
              f"confidence={r['confidence']:.2f} | {', '.join(r['flags'])}")

    print(f"\n✓ Pipeline complete.")


if __name__ == "__main__":
    main()
