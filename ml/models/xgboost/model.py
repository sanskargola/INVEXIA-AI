"""Model artifact, persistence, inference, and explainability interfaces."""

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import joblib
import numpy as np
import pandas as pd

from ._dependency import require_xgboost
from .config import (
    CLASS_NAMES,
    MIN_PREDICTION_HISTORY,
    MODEL_NAME,
    MODEL_VERSION,
    PREDICTION_HORIZON,
    SAVED_MODELS_DIR,
)
from .preprocess import _clean_market_data, prepare_features

logger = logging.getLogger(__name__)


@dataclass
class XGBoostBundle:
    """Independent fitted regression and classification models for one symbol."""

    regressor: Any
    classifier: Any
    regression_imputer: Any
    classification_imputer: Any
    feature_columns: tuple[str, ...]
    symbol: str
    classification_classes: tuple[int, ...]
    majority_class: int
    down_threshold: float
    up_threshold: float
    model_name: str = MODEL_NAME
    model_version: str = MODEL_VERSION


def _artifact_path(symbol: str, directory: Optional[Path] = None) -> Path:
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("A valid stock symbol is required.")
    safe_symbol = re.sub(r"[^A-Za-z0-9._-]", "_", symbol.strip().upper())
    if safe_symbol in {".", ".."}:
        raise ValueError("A valid stock symbol is required.")
    root = Path(directory) if directory is not None else SAVED_MODELS_DIR
    return root / f"{safe_symbol}.joblib"


def save_model(model: XGBoostBundle, path: Optional[str | Path] = None) -> Path:
    """Persist both fitted models and their training-only imputers."""
    if not isinstance(model, XGBoostBundle):
        raise TypeError("model must be an XGBoostBundle.")
    output_path = Path(path) if path is not None else _artifact_path(model.symbol)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, output_path)
    logger.info("Saved model artifact to %s", output_path)
    return output_path


def load_model(
    symbol: str, path: Optional[str | Path] = None
) -> XGBoostBundle:
    """Load a saved symbol model; missing XGBoost is reported explicitly."""
    require_xgboost()
    artifact_path = Path(path) if path is not None else _artifact_path(symbol)
    if not artifact_path.is_file():
        raise FileNotFoundError(f"No trained model artifact found at {artifact_path}.")
    model = joblib.load(artifact_path)
    if not isinstance(model, XGBoostBundle):
        raise TypeError(f"Artifact at {artifact_path} is not a supported model.")
    if symbol and model.symbol.upper() != symbol.upper():
        raise ValueError(f"Artifact symbol {model.symbol!r} does not match {symbol!r}.")
    logger.info("Loaded model artifact from %s", artifact_path)
    return model


def predict_stock(
    data: pd.DataFrame,
    symbol: str,
    model: Optional[XGBoostBundle] = None,
    model_path: Optional[str | Path] = None,
) -> dict[str, Any]:
    """Predict next-session return and direction from the latest market row."""
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("A stock symbol is required for prediction.")
    if model is None:
        model = load_model(symbol, path=model_path)
    if not isinstance(model, XGBoostBundle):
        raise TypeError("model must be an XGBoostBundle.")
    if model.symbol.upper() != symbol.strip().upper():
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
    reg_x = model.regression_imputer.transform(latest)
    class_x = model.classification_imputer.transform(latest)
    predicted_return = float(model.regressor.predict(reg_x)[0])
    if not np.isfinite(predicted_return):
        raise ValueError("The fitted regressor returned a non-finite prediction.")
    predicted_close = float(current_close * (1 + predicted_return))
    if not np.isfinite(predicted_close) or predicted_close <= 0:
        raise ValueError("The predicted closing price is not valid.")

    predicted_class = _predict_classes(model, class_x)[0]
    probabilities = model.classifier.predict_proba(class_x)[0]
    class_probabilities = {
        CLASS_NAMES[class_value]: float(probability)
        for class_value, probability in zip(model.classification_classes, probabilities)
    }
    for class_name in CLASS_NAMES.values():
        class_probabilities.setdefault(class_name, 0.0)
    importance = get_feature_importance(model, "regression")["gain"]
    top_features = sorted(importance, key=importance.get, reverse=True)[:5]
    response = {
        "symbol": model.symbol,
        "model_name": model.model_name,
        "model_version": model.model_version,
        "prediction_horizon": PREDICTION_HORIZON,
        "current_close": float(current_close),
        "predicted_return": predicted_return,
        "predicted_close": predicted_close,
        "predicted_direction": CLASS_NAMES[predicted_class],
        "predicted_class": CLASS_NAMES[predicted_class],
        "class_probabilities": class_probabilities,
        "top_features": top_features,
        "prediction_timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "success",
    }
    logger.info("Generated %s prediction for %s", model.model_name, model.symbol)
    return response


def _predict_classes(model: XGBoostBundle, features: np.ndarray) -> np.ndarray:
    encoded = np.asarray(model.classifier.predict(features), dtype=int)
    classes = np.asarray(model.classification_classes, dtype=int)
    if np.any(encoded < 0) or np.any(encoded >= len(classes)):
        raise ValueError("The fitted classifier returned an unknown class index.")
    return classes[encoded]


def get_feature_importance(
    model: XGBoostBundle, task: str = "regression"
) -> dict[str, dict[str, float]]:
    """Return feature importance using XGBoost gain, weight, and cover scores."""
    if not isinstance(model, XGBoostBundle):
        raise TypeError("model must be an XGBoostBundle.")
    if task not in {"regression", "classification"}:
        raise ValueError("task must be 'regression' or 'classification'.")
    estimator = model.regressor if task == "regression" else model.classifier
    booster = estimator.get_booster()
    result: dict[str, dict[str, float]] = {}
    for importance_type in ("gain", "weight", "cover"):
        scores = booster.get_score(importance_type=importance_type)
        values = {}
        for index, name in enumerate(model.feature_columns):
            score = scores.get(name, scores.get(f"f{index}", 0.0))
            values[name] = float(score)
        result[importance_type] = values
    return result


def explain_with_shap(
    model: XGBoostBundle, features: pd.DataFrame, task: str = "regression"
) -> Any:
    """Compute SHAP values; install the optional `shap` package to use this."""
    if not isinstance(model, XGBoostBundle):
        raise TypeError("model must be an XGBoostBundle.")
    if task not in {"regression", "classification"}:
        raise ValueError("task must be 'regression' or 'classification'.")
    try:
        import shap
    except ImportError as exc:
        raise ImportError(
            "SHAP explanations require the optional 'shap' dependency. "
            "Install it with `pip install shap`."
        ) from exc
    estimator = model.regressor if task == "regression" else model.classifier
    imputer = (
        model.regression_imputer
        if task == "regression"
        else model.classification_imputer
    )
    aligned = features.reindex(columns=model.feature_columns)
    transformed = imputer.transform(aligned)
    return shap.TreeExplainer(estimator).shap_values(transformed)


def get_model_information(
    model: Optional[XGBoostBundle] = None, symbol: Optional[str] = None
) -> dict[str, Any]:
    """Return JSON-compatible metadata for a model or its expected artifact."""
    if model is not None:
        if not isinstance(model, XGBoostBundle):
            raise TypeError("model must be an XGBoostBundle.")
        return {
            "symbol": model.symbol,
            "model_name": model.model_name,
            "model_version": model.model_version,
            "prediction_horizon": PREDICTION_HORIZON,
            "feature_count": len(model.feature_columns),
            "features": list(model.feature_columns),
            "classification_classes": [
                CLASS_NAMES[class_value] for class_value in model.classification_classes
            ],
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
