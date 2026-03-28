# Market Regime Detection in S&P 500 Historical Data

## The Problem

Markets don't move randomly — they cycle through distinct regimes. Bull runs, bear declines, and choppy sideways action each demand different strategies. Most retail traders treat every market the same. That's expensive.

This project detects regime shifts in S&P 500 data using statistical methods, giving traders a systematic way to identify when the market character has changed — before the drawdown hits.

## Approach

1. **Generate synthetic S&P 500-like price series** with realistic statistical properties (fat tails, volatility clustering, mean reversion)
2. **Compute rolling returns and realised volatility** across multiple lookback windows
3. **Detect regime shifts** using a Hidden Markov Model with 3 states: Bull (low vol, positive drift), Bear (high vol, negative drift), and Sideways (moderate vol, near-zero drift)
4. **Validate transitions** — filter out noise by requiring regime persistence of at least 5 trading days
5. **Output labeled dataset** with regime classifications, confidence scores, and transition dates

## Tech Stack

- **Python 3.10+**
- `numpy`, `pandas` — data manipulation and rolling statistics
- `hmmlearn` — Hidden Markov Model fitting
- `matplotlib` — regime visualization with color-coded overlays
- `scipy` — statistical tests for regime significance

## Sample Output

| date       | close   | daily_return | volatility_20d | regime   | regime_confidence |
|------------|---------|-------------|----------------|----------|-------------------|
| 2024-01-02 | 4742.83 | 0.0031      | 0.0089         | bull     | 0.94              |
| 2024-01-03 | 4704.81 | -0.0080     | 0.0091         | bull     | 0.87              |
| 2024-03-15 | 4228.17 | -0.0215     | 0.0248         | bear     | 0.91              |
| 2024-06-10 | 4501.22 | 0.0004      | 0.0132         | sideways | 0.72              |

## What This Demonstrates

- Statistical modelling applied to financial time series
- Clean data pipeline: generation → transformation → modelling → output
- Practical regime detection that could plug into any trading system
- Professional-grade code structure with docstrings, type hints, and modular design

## Running It

```bash
pip install numpy pandas matplotlib scipy hmmlearn
python analysis.py
```

Generates `sample_output.csv` and a regime visualization plot. No API keys needed — runs entirely on synthetic data.

---

*This is a demonstration sample. A production system would incorporate additional features like volume profiles, cross-asset correlation, and real-time streaming ingestion.*
