"""Metrics for return regression and direction classification."""

import numpy as np
from sklearn.metrics import (
    accuracy_score, confusion_matrix, f1_score, mean_absolute_error,
    mean_squared_error, precision_score, r2_score, recall_score, roc_auc_score,
)

from .config import CLASS_NAMES


def evaluate_regression(model, features, target):
    valid = target.notna() & np.isfinite(target)
    actual = target.loc[valid].to_numpy(dtype=float)
    if len(actual) < 2:
        raise ValueError("At least two valid regression targets are required.")
    predicted = model.predict(features.loc[valid])
    zero = np.zeros_like(actual)

    def metrics(values):
        mse = mean_squared_error(actual, values)
        return {
            "mae": float(mean_absolute_error(actual, values)),
            "mse": float(mse),
            "rmse": float(np.sqrt(mse)),
            "r2": float(r2_score(actual, values)),
        }

    return {"sample_count": len(actual), "model": metrics(predicted),
            "zero_return_baseline": metrics(zero)}


def evaluate_classification(model, features, target, baseline_class=None):
    valid = target.notna()
    actual = target.loc[valid].to_numpy(dtype=int)
    if not len(actual):
        raise ValueError("At least one valid classification target is required.")
    x = features.loc[valid]
    predicted = model.predict(x)
    labels = list(CLASS_NAMES)
    result = {
        "sample_count": len(actual),
        "accuracy": float(accuracy_score(actual, predicted)),
        "precision_macro": float(precision_score(actual, predicted, labels=labels, average="macro", zero_division=0)),
        "recall_macro": float(recall_score(actual, predicted, labels=labels, average="macro", zero_division=0)),
        "f1_macro": float(f1_score(actual, predicted, labels=labels, average="macro", zero_division=0)),
        "confusion_matrix": confusion_matrix(actual, predicted, labels=labels).tolist(),
        "class_order": [CLASS_NAMES[i] for i in labels],
    }
    if hasattr(model, "predict_proba") and len(np.unique(actual)) > 1:
        probabilities = model.predict_proba(x)
        try:
            result["roc_auc_ovr_macro"] = float(
                roc_auc_score(actual, probabilities, labels=model.classes_, multi_class="ovr", average="macro")
            )
        except ValueError:
            result["roc_auc_ovr_macro"] = None
    else:
        result["roc_auc_ovr_macro"] = None
    baseline = 1 if baseline_class is None else int(baseline_class)
    baseline_metrics = {
        "class": CLASS_NAMES[baseline],
        "accuracy": float(accuracy_score(actual, np.full_like(actual, baseline))),
        "strategy": "neutral_class" if baseline_class is None else "training_majority_class",
    }
    if baseline_class is None:
        result["neutral_class_baseline"] = baseline_metrics
    else:
        result["majority_class_baseline"] = baseline_metrics
    return result


def evaluate_model(model, features, regression_target, classification_target=None):
    """Evaluate the fitted regression and optional classification heads."""
    from .model import RandomForestBundle

    if not isinstance(model, RandomForestBundle):
        raise TypeError("model must be a RandomForestBundle.")
    results = {
        "regression": evaluate_regression(
            model.regressor, features, regression_target
        )
    }
    if classification_target is not None:
        results["classification"] = evaluate_classification(
            model.classifier, features, classification_target, model.majority_class
        )
    return results
