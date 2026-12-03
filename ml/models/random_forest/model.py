"""Random Forest persistence and stock prediction."""

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd
from .config import (
    CLASS_NAMES, MIN_PREDICTION_HISTORY, MODEL_NAME, MODEL_VERSION,
    SAVED_MODELS_DIR, UP_THRESHOLD, DOWN_THRESHOLD,
)
from .feature_importance import calculate_feature_importance
from .preprocess import create_regression_target, prepare_features
from .._market_features import clean_market_data

logger = logging.getLogger(__name__)


@dataclass
class RandomForestBundle:
    regressor: Any
    classifier: Any
    feature_columns: tuple[str, ...]
    symbol: str
    down_threshold: float = DOWN_THRESHOLD
    up_threshold: float = UP_THRESHOLD
    majority_class: int = 1
    model_name: str = MODEL_NAME
    model_version: str = MODEL_VERSION


def _path(symbol: str, path: Optional[str | Path] = None) -> Path:
    if not symbol or not symbol.strip():
        raise ValueError("A valid symbol is required.")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", symbol.strip().upper())
    return Path(path) if path else SAVED_MODELS_DIR / f"{safe}.joblib"


def save_model(model: RandomForestBundle, path: Optional[str | Path] = None) -> Path:
    if not isinstance(model, RandomForestBundle):
        raise TypeError("model must be a trained RandomForestBundle.")
    destination = _path(model.symbol, path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, destination)
    logger.info("Saved Random Forest model to %s", destination)
    return destination


def load_model(symbol: str, path: Optional[str | Path] = None) -> RandomForestBundle:
    artifact = _path(symbol, path)
    if not artifact.is_file():
        raise FileNotFoundError(f"No trained model artifact found at {artifact}.")
    model = joblib.load(artifact)
    if not isinstance(model, RandomForestBundle):
        raise TypeError("Artifact is not a RandomForestBundle.")
    if model.symbol.upper() != symbol.upper():
        raise ValueError("Artifact symbol does not match requested symbol.")
    return model


def predict_stock(data: pd.DataFrame, symbol: str, model: Optional[RandomForestBundle] = None,
                  model_path: Optional[str | Path] = None) -> dict[str, Any]:
    if model is None:
        model = load_model(symbol, model_path)
    if model.symbol.upper() != symbol.upper():
        raise ValueError("Model symbol does not match prediction symbol.")
    market = clean_market_data(data)
    if len(market) < MIN_PREDICTION_HISTORY:
        raise ValueError(f"At least {MIN_PREDICTION_HISTORY} history rows are required.")
    features = prepare_features(data).iloc[[-1]].reindex(columns=model.feature_columns)
    if features.isna().all(axis=None):
        raise ValueError("Latest observation has no usable features.")
    predicted_return = float(model.regressor.predict(features)[0])
    direction_id = int(model.classifier.predict(features)[0])
    if not np.isfinite(predicted_return):
        raise ValueError("Regressor returned a non-finite value.")
    predicted_close = float(market["Close"].iloc[-1] * (1 + predicted_return))
    if not np.isfinite(predicted_close) or predicted_close <= 0:
        raise ValueError("The predicted closing price is not valid.")
    probabilities = model.classifier.predict_proba(features)[0]
    important = calculate_feature_importance(
        model.regressor.named_steps["forest"], model.feature_columns
    ).head(5)["feature"].tolist()
    class_probabilities = {name: 0.0 for name in CLASS_NAMES.values()}
    class_probabilities.update({
        CLASS_NAMES[int(label)]: float(prob)
        for label, prob in zip(model.classifier.classes_, probabilities)
    })
    return {
        "symbol": symbol.upper(), "model_name": MODEL_NAME,
        "current_close": float(market["Close"].iloc[-1]),
        "predicted_return": predicted_return,
        "predicted_close": predicted_close,
        "predicted_direction": CLASS_NAMES[direction_id],
        "class_probabilities": class_probabilities,
        "important_features": important, "model_version": model.model_version,
        "prediction_timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "success",
    }


def get_model_information(model: Optional[RandomForestBundle] = None, symbol: Optional[str] = None):
    if model is None:
        if not symbol:
            raise ValueError("Provide a model or symbol.")
        path = _path(symbol)
        return {"symbol": symbol.upper(), "model_name": MODEL_NAME,
                "model_version": MODEL_VERSION,
                "status": "available" if path.is_file() else "not_trained"}
    return {"symbol": model.symbol, "model_name": model.model_name,
            "model_version": model.model_version, "feature_count": len(model.feature_columns),
            "features": list(model.feature_columns), "status": "trained"}
