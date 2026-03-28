# Transaction Anomaly Detection Pipeline

## The Problem

Financial fraud doesn't announce itself. It hides in the noise — a slightly unusual amount, an odd time of day, a new merchant category. Rule-based systems catch the obvious stuff, but sophisticated fraud evolves faster than humans can write rules.

This pipeline uses unsupervised machine learning to detect anomalous transactions without needing labeled fraud examples. It learns what "normal" looks like, then flags everything that doesn't fit.

## Approach

1. **Generate synthetic transaction data** with realistic patterns (time-of-day distributions, amount ranges, merchant categories) plus injected anomalies
2. **Feature engineering** — extract temporal features, amount statistics, velocity metrics, and category encodings
3. **Isolation Forest model** — unsupervised anomaly detection that isolates outliers by random partitioning
4. **Scoring and evaluation** — anomaly scores, precision/recall against known injected anomalies, confusion matrix
5. **Output** — JSON results with transaction details, anomaly scores, and confidence levels

## Tech Stack

- **Python 3.10+**
- `numpy`, `pandas` — data generation and manipulation
- `scikit-learn` — Isolation Forest, preprocessing, metrics
- `json` — structured output
- Standard library only (no deep learning frameworks needed)

## Pipeline Architecture

```
[Synthetic Data] → [Feature Engineering] → [Isolation Forest] → [Scoring] → [Results JSON]
       │                    │                      │                 │
       ▼                    ▼                      ▼                 ▼
  10,000 txns        12 features           contamination=0.02    anomaly scores
  + 200 injected     temporal, amount,     n_estimators=200      + confidence
    anomalies        velocity, category                          + explanations
```

## Sample Output

```json
{
  "transaction_id": "TXN-2024-08847",
  "timestamp": "2024-03-15T03:24:17",
  "amount": 4892.50,
  "merchant_category": "electronics",
  "anomaly_score": -0.72,
  "is_anomaly": true,
  "confidence": 0.91,
  "flags": ["unusual_hour", "high_amount", "velocity_spike"]
}
```

## What This Demonstrates

- End-to-end ML pipeline: data → features → model → evaluation → output
- Feature engineering that captures real patterns (not just raw columns)
- Unsupervised learning — works without labeled training data
- Evaluation methodology with proper metrics (precision, recall, F1)
- Production-ready output format with explainable flags

## Running It

```bash
pip install numpy pandas scikit-learn
python pipeline.py
```

Generates synthetic data, trains the model, evaluates performance, and writes `sample_results.json`.

---

*This is a demonstration sample. Production systems incorporate real-time streaming, model retraining schedules, A/B testing of detection thresholds, and integration with case management systems.*
