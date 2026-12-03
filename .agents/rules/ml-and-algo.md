---
trigger: model_decision
description: "Apply whenever building, editing, or reviewing ML models, feature engineering, technical indicators, backtesting, or algorithmic trading strategies."
---

# INVEXIA — Quantitative ML, Technical Analysis & Algorithmic Trading Rules

Follow these quantitative engineering rules whenever implementing, modifying, or auditing `ml_engine/`, `technical`, `backtest`, `algo`, or related `workers/` modules.

---

## 1. Mandatory Corporate-Action Split & Bonus Adjustment

- **Never feed raw unadjusted historical OHLCV into indicators, backtests, or ML training pipelines.**
- Compute and apply split/bonus/dividend adjustment factors from exchange/provider `Adj Close` ratios (`adj_factor = adj_close / close`):
  - Adjust `open`, `high`, `low`, `close` by `adj_factor`.
  - Adjust `volume` inversely (`volume / adj_factor`) where unadjusted share counts would distort volume features.
- Verify that corporate actions (e.g., 1:2, 1:5, 1:10 splits or 1:1 bonuses) never register as artificial price crashes, gap-downs, or false volatility spikes.

---

## 2. Zero Data Leakage & Strict Chronological Validation

- **Strictly FORBIDDEN:** Random train/test shuffling (`shuffle=True`), k-fold CV across shuffled timestamps, or computing global normalization/imputation statistics across the full dataset.
- **Walk-Forward Splitting Only:**
  - Partition time series strictly chronologically (`train` < `validation` < `test`) using expanding or rolling walk-forward windows.
  - Fit every scaler (`StandardScaler`, `RobustScaler`, `MinMaxScaler`), imputer, and feature encoder **exclusively on the training fold**, then `.transform()` validation/test folds using the fitted parameters.
  - Persist fitted scaler artifacts alongside each model version so inference applies the exact training-fold transformation.
- **Causal Features Only:**
  - Every feature, rolling window, and technical indicator at timestamp `t` MUST be computed solely from observations at `<= t`. Centered rolling windows or future-peeking shifts (`shift(-k)`) are strictly forbidden in feature matrices.

---

## 3. Target Formulation, Sequence Windows & Price Reconstruction

- **Predict Log Returns / Percentage Changes — Never Raw Price Levels:**
  - Train all 6 models (**Linear Regression**, **Random Forest**, **XGBoost**, **LSTM**, **GRU**, **Time-Series Transformer**) to predict next-step log returns (`y_t = ln(AdjClose_{t+1} / AdjClose_t)`) or fractional returns.
  - Sequence neural models (`LSTM`, `GRU`, `Time-Series Transformer`) MUST consume fixed chronological lookback windows (default **60 trading bars**) of scaled causal features.
- **Live Price Reconstruction:**
  - Reconstruct the predicted next price from the latest live/adjusted close `P_live`:
    - `P_pred = P_live * exp(y_hat)` (for log-return targets)
    - `expected_pct_change = (P_pred - P_live) / P_live * 100`
  - Compute prediction confidence intervals from empirical out-of-sample residual distributions (validation-fold quantile or standard error bounds).

---

## 4. Six-Model Evaluation, Versioning & Weighted Ensemble

- Every model family (`linear_regression`, `random_forest`, `xgboost`, `lstm`, `gru`, `transformer`) MUST be trained, serialized, versioned in `ml_models`, and evaluated out-of-sample in `ml_evaluations`.
- Required logged metrics per `(instrument_id, model_id, timeframe, evaluation_window)`:
  - **MAE** (Mean Absolute Error, on reconstructed price and/or return)
  - **RMSE** (Root Mean Squared Error)
  - **MAPE** (Mean Absolute Percentage Error)
  - **Directional Accuracy** (% of correct up/down sign predictions)
- **Weighted Ensemble:**
  - Compute ensemble forecasts using validation-fold performance weights (e.g., softmax/inverse-RMSE weighted by directional reliability, never hand-picked arbitrary weights disconnected from validation metrics).
  - Return full model breakdown, best-performing model, ensemble forecast, expected % change, confidence interval, and optional rule-compatible directional signal (`BUY` / `SELL` / `HOLD`).
- **Scheduled Retraining:**
  - Run post-market retraining jobs in `workers/` after NSE close (> 15:45 IST) to re-evaluate and version new model artifacts without interrupting live inference.

---

## 5. Vectorized Technical Analysis Engine

- Compute **RSI, MACD, SMA, EMA, Bollinger Bands, ATR, VWAP, Stochastic RSI** directly from live/persisted adjusted OHLCV using vectorized `pandas`/`numpy` computations.
- Guard edge cases cleanly (insufficient bar count returns `null`/insufficient-history status rather than fabricated values; zero division in RSI/VWAP/StochRSI handled explicitly).

---

## 6. Unified Algo & Backtesting Parity

- **Single Strategy Interface:**
  - Live Algorithmic Trading (`algo`) and Event-Driven Backtesting (`backtest`) MUST execute the **exact same `BaseStrategy` implementation** (`generate_signal(bar_window, indicator_snapshot, state)`). Never maintain separate rule implementations for backtest vs. live.
- **Zero Look-Ahead Bias in Backtesting:**
  - A signal computed from bar `t` close MUST execute at bar `t+1` open (or next subsequent tick in replay/intraday mode) with configurable slippage and realistic Indian market transaction costs (brokerage, STT, exchange fees, GST, stamp duty).
  - Track full portfolio equity curve, drawdown series, Sharpe ratio, profit factor, win rate, and trade-by-trade audit logs.
- **Live Algo Execution Guardrails:**
  - **Scalping Mode:** High-frequency live tick monitoring with explicit entry trigger, target profit bracket, and stop-loss bracket.
  - **Intraday Mode:** Momentum/indicator rules (RSI, MACD, VWAP, volume filters) with mandatory **auto square-off at 15:15 IST** (`Asia/Kolkata`).
  - Enforce max daily loss limit, max open position cap, idempotency keys per signal bar/tick, and immediate Kill-Switch support.

