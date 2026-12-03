"""Regression and classification metrics with simple reference baselines."""

import logging
from typing import Any, Optional

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)

from .config import CLASS_NAMES
from .model import XGBoostBundle, _predict_classes

logger = logging.getLogger(__name__)


def _regression_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    mse = float(mean_squared_error(actual, predicted))
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": float(r2_score(actual, predicted)),
    }


def _classification_metrics(
    actual: np.ndarray, predicted: np.ndarray
) -> dict[str, Any]:
    labels = [0, 1, 2]
    balanced_accuracy = (
        float(balanced_accuracy_score(actual, predicted))
        if len(np.unique(actual)) > 1
        else float(accuracy_score(actual, predicted))
    )
    return {
        "accuracy": float(accuracy_score(actual, predicted)),
        "balanced_accuracy": balanced_accuracy,
        "precision_macro": float(
            precision_score(actual, predicted, labels=labels, average="macro", zero_division=0)
        ),
        "recall_macro": float(
            recall_score(actual, predicted, labels=labels, average="macro", zero_division=0)
        ),
        "f1_macro": float(
            f1_score(actual, predicted, labels=labels, average="macro", zero_division=0)
        ),
        "f1_weighted": float(
            f1_score(actual, predicted, labels=labels, average="weighted", zero_division=0)
        ),
        "confusion_matrix": confusion_matrix(actual, predicted, labels=labels).tolist(),
        "class_names": [CLASS_NAMES[label] for label in labels],
    }


def evaluate_model(
    model: XGBoostBundle,
    features: pd.DataFrame,
    regression_target: pd.Series,
    classification_target: pd.Series | None = None,
) -> dict[str, Any]:
    """Evaluate one or both heads against held-out labels and simple baselines."""
    if not isinstance(model, XGBoostBundle):
        raise TypeError("model must be an XGBoostBundle.")
    if not isinstance(features, pd.DataFrame):
        raise TypeError("features must be a pandas DataFrame.")
    if not isinstance(regression_target, pd.Series):
        raise TypeError("regression_target must be a pandas Series.")

    result: dict[str, Any] = {}
    regression_y = regression_target.reindex(features.index)
    valid_regression = regression_y.notna() & np.isfinite(regression_y)
    if int(valid_regression.sum()) < 2:
        raise ValueError("At least two valid regression observations are required.")
    reg_x = features.loc[valid_regression].reindex(columns=model.feature_columns)
    reg_y = regression_y.loc[valid_regression].to_numpy(dtype=float)
    reg_x_imputed = model.regression_imputer.transform(reg_x)
    reg_predictions = model.regressor.predict(reg_x_imputed)
    result["regression"] = {
        "sample_count": int(len(reg_y)),
        "model": _regression_metrics(reg_y, reg_predictions),
        "zero_return_baseline": _regression_metrics(reg_y, np.zeros_like(reg_y)),
    }

    if classification_target is not None:
        if not isinstance(classification_target, pd.Series):
            raise TypeError("classification_target must be a pandas Series.")
        class_y = classification_target.reindex(features.index)
        valid_classification = class_y.notna() & np.isfinite(class_y)
        if int(valid_classification.sum()) < 2:
            raise ValueError("At least two valid classification observations are required.")
        class_x = features.loc[valid_classification].reindex(
            columns=model.feature_columns
        )
        class_y_values = class_y.loc[valid_classification].to_numpy(dtype=int)
        class_x_imputed = model.classification_imputer.transform(class_x)
        class_predictions = _predict_classes(model, class_x_imputed)
        class_probabilities = np.zeros((len(class_y_values), 3), dtype=float)
        fitted_probabilities = model.classifier.predict_proba(class_x_imputed)
        for encoded_class, original_class in enumerate(model.classification_classes):
            class_probabilities[:, original_class] = fitted_probabilities[:, encoded_class]
        try:
            roc_auc = (
                float(
                    roc_auc_score(
                        class_y_values,
                        class_probabilities,
                        labels=[0, 1, 2],
                        multi_class="ovr",
                        average="macro",
                    )
                )
                if len(np.unique(class_y_values)) > 1
                else None
            )
        except ValueError:
            roc_auc = None
        majority_predictions = np.full(
            len(class_y_values), model.majority_class, dtype=int
        )
        model_metrics = _classification_metrics(class_y_values, class_predictions)
        model_metrics["roc_auc_ovr_macro"] = roc_auc
        result["classification"] = {
            "sample_count": int(len(class_y_values)),
            "model": model_metrics,
            "majority_class_baseline": {
                "class": CLASS_NAMES[model.majority_class],
                **_classification_metrics(class_y_values, majority_predictions),
            },
        }

    logger.info(
        "Evaluated %s on %d regression observations%s.",
        model.symbol,
        result["regression"]["sample_count"],
        (
            f" and {result['classification']['sample_count']} classification observations"
            if "classification" in result
            else ""
        ),
    )
    return result


def evaluate_regression(
    model: XGBoostBundle, features: pd.DataFrame, target: pd.Series
) -> dict[str, Any]:
    return evaluate_model(model, features, target)["regression"]


def evaluate_classification(
    model: XGBoostBundle,
    features: pd.DataFrame,
    target: pd.Series,
    regression_target: Optional[pd.Series] = None,
) -> dict[str, Any]:
    placeholder = (
        regression_target
        if regression_target is not None
        else pd.Series(np.zeros(len(features)), index=features.index, dtype=float)
    )
    return evaluate_model(model, features, placeholder, target)["classification"]
