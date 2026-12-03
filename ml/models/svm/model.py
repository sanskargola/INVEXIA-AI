"""SVM artifact persistence and prediction."""

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd

from .._market_features import clean_market_data
from .config import CLASS_NAMES, MIN_PREDICTION_HISTORY, MODEL_NAME, MODEL_VERSION, SAVED_MODELS_DIR
from .preprocess import prepare_features

logger = logging.getLogger(__name__)


@dataclass
class SVMBundle:
    classifier: Any
    regressor: Any
    feature_columns: tuple[str, ...]
    symbol: str
    class_names: dict[int, str]
    model_version: str = MODEL_VERSION
    model_name: str = MODEL_NAME


def _path(symbol, path=None):
    if not symbol or not symbol.strip():
        raise ValueError("A valid symbol is required.")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", symbol.strip().upper())
    return Path(path) if path else SAVED_MODELS_DIR / f"{safe}.joblib"


def save_model(model: SVMBundle, path: Optional[str | Path] = None) -> Path:
    if not isinstance(model, SVMBundle):
        raise TypeError("model must be a trained SVMBundle.")
    dest = _path(model.symbol, path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, dest)
    logger.info("Saved SVM model to %s", dest)
    return dest


def load_model(symbol: str, path: Optional[str | Path] = None) -> SVMBundle:
    artifact = _path(symbol, path)
    if not artifact.is_file():
        raise FileNotFoundError(f"No trained model artifact found at {artifact}.")
    model = joblib.load(artifact)
    if not isinstance(model, SVMBundle):
        raise TypeError("Artifact is not a supported SVMBundle.")
    if model.symbol.upper() != symbol.upper():
        raise ValueError("Artifact symbol does not match requested symbol.")
    return model


def predict_stock(data: pd.DataFrame, symbol: str, model: Optional[SVMBundle] = None,
                  model_path: Optional[str | Path] = None) -> dict[str, Any]:
    if model is None:
        model = load_model(symbol, model_path)
    if model.symbol.upper() != symbol.upper():
        raise ValueError("Model symbol does not match prediction symbol.")
    market = clean_market_data(data)
    if len(market) < MIN_PREDICTION_HISTORY:
        raise ValueError(f"At least {MIN_PREDICTION_HISTORY} history rows are required.")
    x = prepare_features(data).iloc[[-1]].reindex(columns=model.feature_columns)
    if x.isna().all(axis=None):
        raise ValueError("Latest observation has no usable features.")
    direction_id = int(model.classifier.predict(x)[0])
    predicted_return = float(model.regressor.predict(x)[0]) if model.regressor is not None else None
    predicted_close = (
        float(market["Close"].iloc[-1] * (1 + predicted_return))
        if predicted_return is not None
        else None
    )
    result = {
        "symbol": symbol.upper(), "model_name": MODEL_NAME,
        "current_close": float(market["Close"].iloc[-1]),
        "predicted_direction": CLASS_NAMES[direction_id],
        "predicted_return": predicted_return,
        "predicted_close": predicted_close,
        "class_probabilities": None,
        "model_version": model.model_version,
        "prediction_timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "success",
    }
    if predicted_return is not None and not np.isfinite(predicted_return):
        raise ValueError("SVR returned a non-finite prediction.")
    if predicted_close is not None and (
        not np.isfinite(predicted_close) or predicted_close <= 0
    ):
        raise ValueError("The predicted closing price is not valid.")
    return result
