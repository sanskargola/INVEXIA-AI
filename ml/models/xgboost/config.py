"""Configuration and feature definitions for XGBoost forecasting."""

from pathlib import Path

MODEL_NAME = "XGBoost"
MODEL_VERSION = "1.0"
PREDICTION_HORIZON = "1 trading day"
MIN_TRAINING_ROWS = 80
MIN_PREDICTION_HISTORY = 50
EARLY_STOPPING_ROUNDS = 20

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
    "VWAP",
]
ADDITIONAL_FEATURES = [
    "Daily Return",
    "Previous Day Return",
    "5-Day Return",
    "10-Day Return",
    "20-Day Return",
    "Price Momentum",
    "High-Low Range",
    "Volume Change",
    "Average Volume",
    "Relative Volume",
    "Rolling Volatility",
    "5-Day Volatility",
    "10-Day Volatility",
    "20-Day Volatility",
]

CLASS_NAMES = {0: "DOWN", 1: "NEUTRAL", 2: "UP"}
DEFAULT_DOWN_THRESHOLD = -0.002
DEFAULT_UP_THRESHOLD = 0.002

PACKAGE_ROOT = Path(__file__).resolve().parents[2]
SAVED_MODELS_DIR = PACKAGE_ROOT / "saved_models" / "xgboost"
