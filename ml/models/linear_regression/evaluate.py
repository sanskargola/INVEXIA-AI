"""Regression metrics and the zero-return comparison baseline."""

import logging
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

from .model import LinearRegressionBundle

logger = logging.getLogger(__name__)


def _metric_set(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    mse = float(mean_squared_error(actual, predicted))
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(actual, predicted)),
    }


def evaluate_model(
    model: LinearRegressionBundle,
    features: pd.DataFrame,
    target: pd.Series,
) -> dict[str, Any]:
    """Evaluate model and zero-return baseline over a held-out chronological set."""
    if not isinstance(model, LinearRegressionBundle):
        raise TypeError("model must be a LinearRegressionBundle.")
    aligned_target = target.reindex(features.index)
    valid = aligned_target.notna() & np.isfinite(aligned_target)
    x_eval = features.loc[valid].reindex(columns=model.feature_columns)
    y_eval = aligned_target.loc[valid].to_numpy(dtype=float)
    if len(y_eval) < 2:
        raise ValueError("At least two valid observations are required for evaluation.")
    predictions = model.estimator.predict(x_eval)
    result = {
        "sample_count": int(len(y_eval)),
        "model": _metric_set(y_eval, predictions),
        "zero_return_baseline": _metric_set(y_eval, np.zeros_like(y_eval)),
    }
    logger.info(
        "Evaluated %s on %d observations (MAE %.6f; baseline MAE %.6f).",
        model.symbol,
        len(y_eval),
        result["model"]["mae"],
        result["zero_return_baseline"]["mae"],
    )
    return result
