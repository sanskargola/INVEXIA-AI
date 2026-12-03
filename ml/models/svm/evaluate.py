"""SVC and SVR evaluation with simple chronological baselines."""

import numpy as np
from sklearn.metrics import (
    accuracy_score, confusion_matrix, f1_score, mean_absolute_error,
    mean_squared_error, precision_score, r2_score, recall_score, roc_auc_score,
)

from .config import CLASS_NAMES


def evaluate_model(model, features, target, task="classification", baseline_class=None):
    valid = target.notna() & np.isfinite(target)
    x, actual = features.loc[valid], target.loc[valid].to_numpy()
    if not len(actual):
        raise ValueError("No valid targets are available for evaluation.")
    predicted = model.predict(x)
    if task == "regression":
        if len(actual) < 2:
            raise ValueError("At least two targets are required for regression metrics.")

        def metric(values):
            mse = mean_squared_error(actual, values)
            return {"mae": float(mean_absolute_error(actual, values)), "mse": float(mse),
                    "rmse": float(np.sqrt(mse)), "r2": float(r2_score(actual, values))}
        return {"sample_count": len(actual), "model": metric(predicted),
                "zero_return_baseline": metric(np.zeros_like(actual))}
    result = {
        "sample_count": len(actual),
        "accuracy": float(accuracy_score(actual, predicted)),
        "precision_macro": float(precision_score(actual, predicted, labels=[0, 1, 2],
                                                   average="macro", zero_division=0)),
        "recall_macro": float(recall_score(actual, predicted, labels=[0, 1, 2],
                                            average="macro", zero_division=0)),
        "f1_macro": float(f1_score(actual, predicted, labels=[0, 1, 2],
                                    average="macro", zero_division=0)),
        "confusion_matrix": confusion_matrix(actual, predicted, labels=[0, 1, 2]).tolist(),
        "class_order": [CLASS_NAMES[i] for i in [0, 1, 2]],
    }
    if len(np.unique(actual)) > 1:
        try:
            result["roc_auc_ovr_macro"] = float(
                roc_auc_score(actual, model.decision_function(x), multi_class="ovr",
                              labels=model.classes_, average="macro")
            )
        except (ValueError, TypeError):
            result["roc_auc_ovr_macro"] = None
    else:
        result["roc_auc_ovr_macro"] = None
    baseline = 1 if baseline_class is None else int(baseline_class)
    result["baseline"] = {
        "class": CLASS_NAMES[baseline],
        "accuracy": float(accuracy_score(actual, np.full_like(actual, baseline))),
        "strategy": "neutral_class" if baseline_class is None else "training_majority_class",
    }
    return result
