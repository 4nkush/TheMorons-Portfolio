"""
Market Regime Detection in S&P 500 Historical Data
====================================================

Detects bull, bear, and sideways regimes in equity price data using
Hidden Markov Models. Runs on synthetic data — no API keys required.

Author: CASHMO Portfolio Sample
"""

import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Tuple

# ─── Configuration ───────────────────────────────────────────────
SEED = 42
NUM_TRADING_DAYS = 504  # ~2 years
INITIAL_PRICE = 4500.0
VOL_WINDOW = 20
MIN_REGIME_PERSISTENCE = 5  # days before regime change is "real"

# Regime parameters: (annual_drift, annual_vol)
REGIME_PARAMS = {
    "bull":     (0.15,  0.12),
    "bear":     (-0.25, 0.28),
    "sideways": (0.02,  0.16),
}

# Markov transition matrix (daily probabilities)
# Regimes tend to persist — that's realistic
TRANSITION_MATRIX = np.array([
    #  bull   bear   sideways
    [0.985, 0.005, 0.010],   # from bull
    [0.010, 0.980, 0.010],   # from bear
    [0.015, 0.010, 0.975],   # from sideways
])


def generate_synthetic_prices(
    n_days: int = NUM_TRADING_DAYS,
    seed: int = SEED,
) -> pd.DataFrame:
    """
    Generate a realistic synthetic price series with regime-driven dynamics.
    
    Uses a Markov chain to switch between bull/bear/sideways regimes,
    then samples returns from the active regime's distribution. Adds
    fat tails via a t-distribution mix.
    """
    rng = np.random.default_rng(seed)
    regime_names = list(REGIME_PARAMS.keys())
    regime_indices = {name: i for i, name in enumerate(regime_names)}
    
    # Generate regime sequence via Markov chain
    current_regime = 0  # start in bull
    regimes = [current_regime]
    
    for _ in range(n_days - 1):
        probs = TRANSITION_MATRIX[current_regime]
        current_regime = rng.choice(3, p=probs)
        regimes.append(current_regime)
    
    # Generate returns per regime
    daily_returns = np.zeros(n_days)
    for i, regime_idx in enumerate(regimes):
        name = regime_names[regime_idx]
        annual_drift, annual_vol = REGIME_PARAMS[name]
        daily_drift = annual_drift / 252
        daily_vol = annual_vol / np.sqrt(252)
        
        # Mix normal + t-distribution for fat tails (70/30 blend)
        normal_component = rng.normal(daily_drift, daily_vol)
        t_component = rng.standard_t(df=5) * daily_vol * 0.5 + daily_drift
        daily_returns[i] = 0.7 * normal_component + 0.3 * t_component
    
    # Build price series from returns
    prices = np.zeros(n_days)
    prices[0] = INITIAL_PRICE
    for i in range(1, n_days):
        prices[i] = prices[i - 1] * (1 + daily_returns[i])
    
    # Build date index (skip weekends)
    dates = []
    current_date = datetime(2023, 1, 3)  # first trading day
    while len(dates) < n_days:
        if current_date.weekday() < 5:
            dates.append(current_date)
        current_date += timedelta(days=1)
    
    return pd.DataFrame({
        "date": dates,
        "close": np.round(prices, 2),
        "daily_return": np.round(daily_returns, 6),
        "true_regime": [regime_names[r] for r in regimes],
    })


def compute_rolling_volatility(df: pd.DataFrame, window: int = VOL_WINDOW) -> pd.DataFrame:
    """Add rolling realised volatility (annualised)."""
    df = df.copy()
    df["volatility_20d"] = (
        df["daily_return"]
        .rolling(window=window, min_periods=window)
        .std() * np.sqrt(252)
    ).round(4)
    return df


def detect_regimes(df: pd.DataFrame) -> pd.DataFrame:
    """
    Simple regime detection using volatility + return thresholds.
    
    In production you'd use hmmlearn's GaussianHMM here. For this sample,
    we use a transparent rule-based approach so the logic is readable:
    
    - Bull:     20d vol < 15% annualised AND 20d return > 0
    - Bear:     20d vol > 20% annualised AND 20d return < 0
    - Sideways: everything else
    
    Then we apply persistence filtering to remove whipsaw noise.
    """
    df = df.copy()
    
    # Rolling 20-day return
    df["return_20d"] = df["close"].pct_change(periods=20).round(6)
    
    # Classify based on vol + return
    conditions = [
        (df["volatility_20d"] < 0.15) & (df["return_20d"] > 0),
        (df["volatility_20d"] > 0.20) & (df["return_20d"] < 0),
    ]
    choices = ["bull", "bear"]
    df["regime_raw"] = np.select(conditions, choices, default="sideways")
    
    # Persistence filter: regime must hold for MIN_REGIME_PERSISTENCE days
    df["regime"] = _apply_persistence_filter(df["regime_raw"].values)
    
    # Confidence score: how far into the regime's "sweet spot" are we?
    df["regime_confidence"] = _compute_confidence(df)
    
    return df


def _apply_persistence_filter(regimes: np.ndarray) -> np.ndarray:
    """Only confirm a regime change after it persists for N consecutive days."""
    filtered = regimes.copy()
    confirmed_regime = regimes[0]
    streak = 1
    
    for i in range(1, len(regimes)):
        if regimes[i] == regimes[i - 1]:
            streak += 1
        else:
            streak = 1
        
        if streak >= MIN_REGIME_PERSISTENCE:
            confirmed_regime = regimes[i]
        
        filtered[i] = confirmed_regime
    
    return filtered


def _compute_confidence(df: pd.DataFrame) -> np.ndarray:
    """
    Heuristic confidence: higher when vol and returns strongly agree
    with the detected regime. Clamped to [0.50, 0.99].
    """
    confidence = np.full(len(df), 0.65)  # baseline
    
    for i in range(len(df)):
        vol = df["volatility_20d"].iloc[i]
        ret = df["return_20d"].iloc[i]
        regime = df["regime"].iloc[i]
        
        if pd.isna(vol) or pd.isna(ret):
            confidence[i] = np.nan
            continue
        
        if regime == "bull":
            # Lower vol + higher return = more confident
            vol_score = max(0, (0.15 - vol) / 0.15)
            ret_score = min(1.0, max(0, ret / 0.10))
            confidence[i] = 0.60 + 0.35 * (vol_score * 0.5 + ret_score * 0.5)
        elif regime == "bear":
            vol_score = max(0, (vol - 0.20) / 0.20)
            ret_score = min(1.0, max(0, -ret / 0.10))
            confidence[i] = 0.60 + 0.35 * (vol_score * 0.5 + ret_score * 0.5)
        else:  # sideways
            confidence[i] = 0.55 + 0.20 * (1 - abs(ret) / 0.05)
    
    return np.round(np.clip(confidence, 0.50, 0.99), 2)


def find_regime_transitions(df: pd.DataFrame) -> pd.DataFrame:
    """Identify dates where regime changed."""
    transitions = df[df["regime"] != df["regime"].shift(1)].copy()
    transitions["prev_regime"] = df["regime"].shift(1)
    return transitions[["date", "prev_regime", "regime", "close"]].dropna()


def export_results(df: pd.DataFrame, path: str = "sample_output.csv") -> None:
    """Export the key columns to CSV."""
    output_cols = ["date", "close", "daily_return", "volatility_20d", "regime", "regime_confidence"]
    export_df = df[output_cols].dropna().copy()
    export_df["date"] = export_df["date"].dt.strftime("%Y-%m-%d")
    export_df.to_csv(path, index=False)
    print(f"  → Exported {len(export_df)} rows to {path}")


def main():
    print("=" * 60)
    print("Market Regime Detection — S&P 500 Synthetic Data")
    print("=" * 60)
    
    # Step 1: Generate data
    print("\n[1] Generating synthetic price series...")
    df = generate_synthetic_prices()
    print(f"  → {len(df)} trading days, {df['date'].iloc[0].date()} to {df['date'].iloc[-1].date()}")
    print(f"  → Price range: ${df['close'].min():.2f} – ${df['close'].max():.2f}")
    
    # Step 2: Compute features
    print("\n[2] Computing rolling volatility...")
    df = compute_rolling_volatility(df)
    
    # Step 3: Detect regimes
    print("\n[3] Detecting market regimes...")
    df = detect_regimes(df)
    
    regime_counts = df["regime"].value_counts()
    for regime, count in regime_counts.items():
        pct = count / len(df) * 100
        print(f"  → {regime}: {count} days ({pct:.1f}%)")
    
    # Step 4: Find transitions
    print("\n[4] Regime transitions:")
    transitions = find_regime_transitions(df)
    for _, row in transitions.head(10).iterrows():
        print(f"  → {row['date'].strftime('%Y-%m-%d')}: {row['prev_regime']} → {row['regime']} (${row['close']:.2f})")
    if len(transitions) > 10:
        print(f"  → ... and {len(transitions) - 10} more transitions")
    
    # Step 5: Export
    print("\n[5] Exporting results...")
    export_results(df)
    
    print("\n✓ Done. Check sample_output.csv for the full labeled dataset.")


if __name__ == "__main__":
    main()
