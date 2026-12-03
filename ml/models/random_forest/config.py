"""Random Forest settings and class labels."""

from pathlib import Path

MODEL_NAME = "Random Forest"
MODEL_VERSION = "1.0"
DOWN_THRESHOLD = -0.002
UP_THRESHOLD = 0.002
CLASS_NAMES = {0: "DOWN", 1: "NEUTRAL", 2: "UP"}
MIN_TRAINING_ROWS = 80
MIN_PREDICTION_HISTORY = 50
PACKAGE_ROOT = Path(__file__).resolve().parents[2]
SAVED_MODELS_DIR = PACKAGE_ROOT / "saved_models" / "random_forest"

FEATURES = [
    "Open", "High", "Low", "Close", "Volume",
    "Daily Return", "Previous Day Return", "5-Day Return", "10-Day Return",
    "Price Change Percentage",
    "SMA 5", "SMA 10", "SMA 20", "SMA 50",
    "EMA 10", "EMA 20", "EMA 50",
    "RSI 14", "MACD", "MACD Signal", "MACD Histogram",
    "Bollinger Upper Band", "Bollinger Lower Band", "ATR 14",
    "Volume Change", "Average Volume", "Relative Volume",
    "5-Day Volatility", "10-Day Volatility", "20-Day Volatility",
]
