"""Configuration and feature definitions for the forecasting model."""

from pathlib import Path

MODEL_NAME = "Linear Regression"
MODEL_VERSION = "1.0"
PREDICTION_HORIZON = "1 trading day"
MIN_TRAINING_ROWS = 20
MIN_PREDICTION_HISTORY = 50

MARKET_FEATURES = ["Open", "High", "Low", "Close", "Volume"]
TECHNICAL_FEATURES = [
    "SMA 5",
    "SMA 10",
    "SMA 20",
    "SMA 50",
    "EMA 10",
    "EMA 20",
    "EMA 50",
    "RSI 14",
    "MACD",
    "MACD Signal",
    "MACD Histogram",
    "Bollinger Upper Band",
    "Bollinger Lower Band",
    "ATR 14",
]
ADDITIONAL_FEATURES = [
    "Daily Return",
    "Previous Day Return",
    "5-Day Return",
    "10-Day Return",
    "Volume Change",
    "Rolling Volatility",
]

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
SAVED_MODELS_DIR = PACKAGE_ROOT / "saved_models" / "linear_regression"
