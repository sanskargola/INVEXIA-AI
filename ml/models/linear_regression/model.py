"""Model artifact, persistence, and inference interfaces."""

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.pipeline import Pipeline

from .config import (
    MIN_PREDICTION_HISTORY,
    MODEL_NAME,
    MODEL_VERSION,
    PREDICTION_HORIZON,
    SAVED_MODELS_DIR,
)
from .preprocess import _clean_market_data, prepare_features

logger = logging.getLogger(__name__)


@dataclass
class LinearRegressionBundle:
    """A fitted preprocessing-and-regression pipeline with its feature schema."""

    estimator: Pipeline
    feature_columns: tuple[str, ...]
    symbol: str
    model_name: str = MODEL_NAME
    model_version: str = MODEL_VERSION


def _artifact_path(symbol: str, directory: Optional[Path] = None) -> Path:
    safe_symbol = re.sub(r"[^A-Za-z0-9._-]", "_", symbol.strip().upper())
    if not safe_symbol or safe_symbol in {".", ".."}:
        raise ValueError("A valid stock symbol is required.")
    root = Path(directory) if directory is not None else SAVED_MODELS_DIR
    return root / f"{safe_symbol}.joblib"


def save_model(
    model: LinearRegressionBundle,
    path: Optional[str | Path] = None,
) -> Path:
    """Persist the complete fitted model, including imputer and scaler."""
    if not isinstance(model, LinearRegressionBundle):
        raise TypeError("model must be a fitted LinearRegressionBundle.")
    output_path = Path(path) if path is not None else _artifact_path(model.symbol)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, output_path)
    logger.info("Saved model artifact to %s", output_path)
    return output_path


def load_model(
    symbol: str, path: Optional[str | Path] = None
) -> LinearRegressionBundle:
    """Load a previously saved model artifact for a stock symbol."""
    artifact_path = Path(path) if path is not None else _artifact_path(symbol)
    if not artifact_path.is_file():
        raise FileNotFoundError(f"No trained model artifact found at {artifact_path}.")
    model = joblib.load(artifact_path)
    if not isinstance(model, LinearRegressionBundle):
        raise TypeError(f"Artifact at {artifact_path} is not a supported model.")
    if symbol and model.symbol.upper() != symbol.upper():
        raise ValueError(
            f"Artifact symbol {model.symbol!r} does not match {symbol!r}."
        )
    logger.info("Loaded model artifact from %s", artifact_path)
    return model


def predict_stock(
    data: pd.DataFrame,
    symbol: str,
    model: Optional[LinearRegressionBundle] = None,
    model_path: Optional[str | Path] = None,
) -> dict[str, Any]:
    """Predict next-session return and price from the latest historical candle."""
    if model is None:
        model = load_model(symbol, path=model_path)
    if model.symbol.upper() != symbol.upper():
        raise ValueError(
            f"Model for {model.symbol!r} cannot predict symbol {symbol!r}."
        )

    market = _clean_market_data(data)
    if len(market) < MIN_PREDICTION_HISTORY:
        raise ValueError(
            f"At least {MIN_PREDICTION_HISTORY} historical rows are required; "
            f"received {len(market)}."
        )
    current_close = market["Close"].iloc[-1]
    if not np.isfinite(current_close) or current_close <= 0:
        raise ValueError("The latest row does not contain a valid closing price.")

    features = prepare_features(data)
    latest = features.iloc[[-1]].reindex(columns=model.feature_columns)
    if latest.empty or latest.isna().all(axis=None):
        raise ValueError("The latest market row has no usable prediction features.")

    predicted_return = float(model.estimator.predict(latest)[0])
    if not np.isfinite(predicted_return):
        raise ValueError("The fitted model returned a non-finite prediction.")
    predicted_close = float(current_close * (1 + predicted_return))
    if not np.isfinite(predicted_close) or predicted_close <= 0:
        raise ValueError("The predicted closing price is not valid.")

    response = {
        "symbol": symbol.upper(),
        "model_name": model.model_name,
        "prediction_horizon": PREDICTION_HORIZON,
        "current_close": float(current_close),
        "predicted_return": predicted_return,
        "predicted_close": predicted_close,
        "predicted_direction": "UP" if predicted_return > 0 else (
            "DOWN" if predicted_return < 0 else "FLAT"
        ),
        "model_version": model.model_version,
        "prediction_timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "success",
    }
    logger.info("Generated %s prediction for %s", model.model_name, symbol.upper())
    return response


def get_model_information(
    model: Optional[LinearRegressionBundle] = None,
    symbol: Optional[str] = None,
) -> dict[str, Any]:
    """Return JSON-compatible metadata for a model or its expected artifact."""
    if model is not None:
        return {
            "symbol": model.symbol,
            "model_name": model.model_name,
            "model_version": model.model_version,
            "prediction_horizon": PREDICTION_HORIZON,
            "feature_count": len(model.feature_columns),
            "features": list(model.feature_columns),
            "status": "trained",
        }
    if not symbol:
        raise ValueError("Provide a model or symbol to get model information.")
    artifact_path = _artifact_path(symbol)
    return {
        "symbol": symbol.upper(),
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "prediction_horizon": PREDICTION_HORIZON,
        "artifact_path": str(artifact_path),
        "status": "available" if artifact_path.is_file() else "not_trained",
    }
