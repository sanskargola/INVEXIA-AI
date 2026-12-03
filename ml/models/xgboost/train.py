"""Chronological model selection and training for independent XGBoost heads."""

import inspect
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.metrics import f1_score, mean_absolute_error
from sklearn.utils.class_weight import compute_sample_weight

from ._dependency import require_xgboost
from .config import (
    DEFAULT_DOWN_THRESHOLD,
    DEFAULT_UP_THRESHOLD,
    EARLY_STOPPING_ROUNDS,
    MIN_TRAINING_ROWS,
    MODEL_NAME,
    MODEL_VERSION,
    SAVED_MODELS_DIR,
)
from .evaluate import evaluate_model
from .model import XGBoostBundle, get_feature_importance, save_model
from .preprocess import (
    prepare_classification_target,
    prepare_features,
    prepare_target,
)

logger = logging.getLogger(__name__)

_DEFAULT_REGRESSION_GRID = (
    {"n_estimators": 250, "max_depth": 3, "learning_rate": 0.05},
    {"n_estimators": 250, "max_depth": 5, "learning_rate": 0.05},
)
_DEFAULT_CLASSIFICATION_GRID = (
    {"n_estimators": 250, "max_depth": 3, "learning_rate": 0.05},
    {"n_estimators": 250, "max_depth": 5, "learning_rate": 0.05},
)


def _parameter_candidates(
    candidates: Optional[Sequence[Mapping[str, Any]]],
    defaults: Sequence[Mapping[str, Any]],
    label: str,
) -> list[dict[str, Any]]:
    values = defaults if candidates is None else candidates
    if isinstance(values, (str, bytes)) or not values:
        raise ValueError(f"{label} parameter candidates must be a non-empty sequence.")
    result = []
    for candidate in values:
        if not isinstance(candidate, Mapping):
            raise TypeError(f"Each {label} parameter candidate must be a mapping.")
        result.append(dict(candidate))
    return result


def _supported_parameters(callable_object: Any) -> set[str]:
    try:
        return set(inspect.signature(callable_object).parameters)
    except (TypeError, ValueError):
        return set()


def _fit_candidate(
    estimator_class: Any,
    params: Mapping[str, Any],
    train_x: np.ndarray,
    train_y: np.ndarray,
    validation_x: Optional[np.ndarray],
    validation_y: Optional[np.ndarray],
    eval_metric: str,
    early_stopping_rounds: int,
    sample_weight: Optional[np.ndarray] = None,
) -> tuple[Any, bool]:
    kwargs = {"n_jobs": 1, "random_state": 42, "tree_method": "hist", **params}
    fit_kwargs: dict[str, Any] = {"verbose": False}
    if validation_x is not None and validation_y is not None:
        fit_kwargs["eval_set"] = [(validation_x, validation_y)]
    if sample_weight is not None:
        fit_kwargs["sample_weight"] = sample_weight
    constructor_parameters = _supported_parameters(estimator_class)
    fit_parameters = _supported_parameters(estimator_class.fit)
    has_validation_set = validation_x is not None and validation_y is not None
    has_constructor_kwargs = any(
        parameter.kind is inspect.Parameter.VAR_KEYWORD
        for parameter in inspect.signature(estimator_class).parameters.values()
    )
    is_xgboost_estimator = estimator_class.__module__.startswith("xgboost.")
    if (
        "eval_metric" in constructor_parameters
        or (is_xgboost_estimator and has_constructor_kwargs)
    ) and has_validation_set:
        kwargs["eval_metric"] = eval_metric
    elif "eval_metric" in fit_parameters and has_validation_set:
        fit_kwargs["eval_metric"] = eval_metric

    early_stopping_used = False
    if "early_stopping_rounds" in constructor_parameters and has_validation_set:
        kwargs["early_stopping_rounds"] = early_stopping_rounds
        early_stopping_used = True
    elif "early_stopping_rounds" in fit_parameters and has_validation_set:
        fit_kwargs["early_stopping_rounds"] = early_stopping_rounds
        early_stopping_used = True
    elif is_xgboost_estimator and has_constructor_kwargs and has_validation_set:
        xgb_version = require_xgboost().__version__.split(".")
        if int(xgb_version[0]) >= 2:
            kwargs["early_stopping_rounds"] = early_stopping_rounds
            early_stopping_used = True

    estimator = estimator_class(**kwargs)
    estimator.fit(train_x, train_y, **fit_kwargs)
    return estimator, early_stopping_used


def _split_indices(sample_count: int) -> tuple[slice, slice, slice, dict[str, int]]:
    if sample_count < MIN_TRAINING_ROWS:
        raise ValueError(
            f"At least {MIN_TRAINING_ROWS} labeled observations are required; "
            f"received {sample_count}."
        )
    train_end = int(sample_count * 0.70)
    validation_end = int(sample_count * 0.85)
    raw_counts = (
        train_end,
        validation_end - train_end,
        sample_count - validation_end,
    )
    if min(raw_counts) < 3:
        raise ValueError("Not enough samples for non-empty 70/15/15 chronological splits.")
    # Labels look one session ahead, so drop the last row in each pre-test block.
    train_slice = slice(0, train_end - 1)
    validation_slice = slice(train_end, validation_end - 1)
    test_slice = slice(validation_end, sample_count)
    if min(
        train_slice.stop,
        validation_slice.stop - validation_slice.start,
        test_slice.stop - test_slice.start,
    ) < 2:
        raise ValueError("Not enough samples after purging split-boundary labels.")
    return train_slice, validation_slice, test_slice, {
        "train_raw_samples": raw_counts[0],
        "validation_raw_samples": raw_counts[1],
        "test_raw_samples": raw_counts[2],
        "train_samples": train_slice.stop - train_slice.start,
        "validation_samples": validation_slice.stop - validation_slice.start,
        "test_samples": test_slice.stop - test_slice.start,
        "boundary_purged_samples": 2,
    }


def train_model(
    data: pd.DataFrame,
    symbol: str,
    output_dir: Optional[str | Path] = None,
    *,
    down_threshold: float = DEFAULT_DOWN_THRESHOLD,
    up_threshold: float = DEFAULT_UP_THRESHOLD,
    regression_param_grid: Optional[Sequence[Mapping[str, Any]]] = None,
    classification_param_grid: Optional[Sequence[Mapping[str, Any]]] = None,
    early_stopping_rounds: int = EARLY_STOPPING_ROUNDS,
) -> dict[str, Any]:
    """Select and train separate regressors and classifiers on chronological data."""
    xgb = require_xgboost()
    if not isinstance(symbol, str) or not symbol.strip():
        raise ValueError("A stock symbol is required for training.")
    if not isinstance(early_stopping_rounds, int) or early_stopping_rounds < 1:
        raise ValueError("early_stopping_rounds must be a positive integer.")

    features = prepare_features(data)
    regression_target = prepare_target(data, features)
    classification_target = prepare_classification_target(
        data,
        down_threshold=down_threshold,
        up_threshold=up_threshold,
        features=features,
    )
    valid = (
        regression_target.notna()
        & np.isfinite(regression_target)
        & classification_target.notna()
        & np.isfinite(classification_target)
    )
    features = features.loc[valid]
    regression_target = regression_target.loc[valid].astype(float)
    classification_target = classification_target.loc[valid].astype(int)
    if not features.index.is_monotonic_increasing:
        features = features.sort_index()
        regression_target = regression_target.reindex(features.index)
        classification_target = classification_target.reindex(features.index)

    train_slice, validation_slice, test_slice, split_report = _split_indices(
        len(features)
    )
    train_x = features.iloc[train_slice]
    validation_x = features.iloc[validation_slice]
    test_x = features.iloc[test_slice]
    train_reg_y = regression_target.iloc[train_slice].to_numpy(dtype=float)
    validation_reg_y = regression_target.iloc[validation_slice].to_numpy(dtype=float)
    train_class_y = classification_target.iloc[train_slice].to_numpy(dtype=int)
    validation_class_y = classification_target.iloc[validation_slice].to_numpy(dtype=int)
    if len(np.unique(train_class_y)) < 2:
        raise ValueError(
            "The training partition contains fewer than two direction classes; "
            "adjust classification thresholds or provide more varied data."
        )

    regression_imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    classification_imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    train_reg_x = regression_imputer.fit_transform(train_x)
    validation_reg_x = regression_imputer.transform(validation_x)
    test_reg_x = regression_imputer.transform(test_x)
    train_class_x = classification_imputer.fit_transform(train_x)
    validation_class_x = classification_imputer.transform(validation_x)
    test_class_x = classification_imputer.transform(test_x)

    regression_candidates = _parameter_candidates(
        regression_param_grid, _DEFAULT_REGRESSION_GRID, "regression"
    )
    classification_candidates = _parameter_candidates(
        classification_param_grid, _DEFAULT_CLASSIFICATION_GRID, "classification"
    )

    best_regressor = None
    best_regression_score = float("inf")
    best_regression_info: dict[str, Any] = {}
    regression_selection = []
    for params in regression_candidates:
        candidate, stopped = _fit_candidate(
            xgb.XGBRegressor,
            params,
            train_reg_x,
            train_reg_y,
            validation_reg_x,
            validation_reg_y,
            "rmse",
            early_stopping_rounds,
        )
        predictions = candidate.predict(validation_reg_x)
        score = float(mean_absolute_error(validation_reg_y, predictions))
        regression_selection.append(
            {"params": params, "validation_mae": score, "early_stopping_used": stopped}
        )
        if score < best_regression_score:
            best_regressor = candidate
            best_regression_score = score
            best_regression_info = {
                "params": params,
                "validation_mae": score,
                "early_stopping_used": stopped,
            }

    classification_classes = tuple(
        int(value) for value in np.unique(train_class_y)
    )
    class_to_index = {
        class_value: index for index, class_value in enumerate(classification_classes)
    }
    encoded_train_class_y = np.asarray(
        [class_to_index[value] for value in train_class_y], dtype=int
    )
    encoded_validation_class_y = np.asarray(
        [class_to_index.get(value, -1) for value in validation_class_y], dtype=int
    )
    majority_class = int(
        np.bincount(train_class_y, minlength=3).argmax()
    )

    best_classifier = None
    best_classification_score = float("-inf")
    best_classification_info: dict[str, Any] = {}
    classification_selection = []
    valid_validation_classes = encoded_validation_class_y >= 0
    for params in classification_candidates:
        candidate, stopped = _fit_candidate(
            xgb.XGBClassifier,
            params,
            train_class_x,
            encoded_train_class_y,
            (
                validation_class_x[valid_validation_classes]
                if valid_validation_classes.any()
                else None
            ),
            (
                encoded_validation_class_y[valid_validation_classes]
                if valid_validation_classes.any()
                else None
            ),
            "mlogloss",
            early_stopping_rounds,
            compute_sample_weight("balanced", encoded_train_class_y),
        )
        encoded_predictions = np.asarray(
            candidate.predict(validation_class_x), dtype=int
        )
        predictions = np.asarray(classification_classes, dtype=int)[
            encoded_predictions
        ]
        score = float(
            f1_score(
                validation_class_y[valid_validation_classes],
                predictions[valid_validation_classes],
                labels=[0, 1, 2],
                average="macro",
                zero_division=0,
            )
        )
        classification_selection.append(
            {
                "params": params,
                "validation_f1_macro": score,
                "early_stopping_used": stopped,
                "validation_classes_not_in_training": int(
                    (~valid_validation_classes).sum()
                ),
            }
        )
        if score > best_classification_score:
            best_classifier = candidate
            best_classification_score = score
            best_classification_info = {
                "params": params,
                "validation_f1_macro": score,
                "early_stopping_used": stopped,
                "validation_classes_not_in_training": int(
                    (~valid_validation_classes).sum()
                ),
            }

    if best_regressor is None or best_classifier is None:
        raise RuntimeError("XGBoost parameter selection did not produce fitted models.")

    bundle = XGBoostBundle(
        regressor=best_regressor,
        classifier=best_classifier,
        regression_imputer=regression_imputer,
        classification_imputer=classification_imputer,
        feature_columns=tuple(features.columns),
        symbol=symbol.strip().upper(),
        classification_classes=classification_classes,
        majority_class=majority_class,
        down_threshold=float(down_threshold),
        up_threshold=float(up_threshold),
    )

    validation_metrics = evaluate_model(
        bundle,
        validation_x,
        regression_target.iloc[validation_slice],
        classification_target.iloc[validation_slice],
    )
    test_metrics = evaluate_model(
        bundle,
        test_x,
        regression_target.iloc[test_slice],
        classification_target.iloc[test_slice],
    )

    destination = Path(output_dir) if output_dir is not None else SAVED_MODELS_DIR
    destination.mkdir(parents=True, exist_ok=True)
    artifact_path = save_model(bundle, destination / f"{_safe_symbol(symbol)}.joblib")
    report = {
        "symbol": bundle.symbol,
        "model_name": MODEL_NAME,
        "model_version": MODEL_VERSION,
        "split": {
            "strategy": "chronological",
            "train_fraction": 0.70,
            "validation_fraction": 0.15,
            "test_fraction": 0.15,
            **split_report,
        },
        "parameter_selection": {
            "regression_metric": "validation_mae",
            "classification_metric": "validation_f1_macro",
            "regression_candidates": regression_selection,
            "classification_candidates": classification_selection,
            "selected_regression": best_regression_info,
            "selected_classification": best_classification_info,
        },
        "classification": {
            "down_threshold": float(down_threshold),
            "up_threshold": float(up_threshold),
            "trained_classes": list(classification_classes),
            "majority_class": majority_class,
        },
        "validation": validation_metrics,
        "test": test_metrics,
        "feature_importance": {
            "regression": get_feature_importance(bundle, "regression"),
            "classification": get_feature_importance(bundle, "classification"),
        },
        "artifact_path": str(artifact_path),
        "evaluation_timestamp": datetime.now(timezone.utc).isoformat(),
    }
    report_path = destination / f"{_safe_symbol(symbol)}_evaluation.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info("Saved evaluation report to %s", report_path)
    return {"model": bundle, "evaluation": report}


def tune_hyperparameters(data: pd.DataFrame, symbol: str, **kwargs: Any) -> dict[str, Any]:
    """Run validation-based model selection and return the selected settings."""
    result = train_model(data, symbol, **kwargs)
    return result["evaluation"]["parameter_selection"]


def train_regressor(data: pd.DataFrame, symbol: str, **kwargs: Any) -> Any:
    """Train the regression head and return its fitted estimator."""
    return train_model(data, symbol, **kwargs)["model"].regressor


def train_classifier(data: pd.DataFrame, symbol: str, **kwargs: Any) -> Any:
    """Train the classification head and return its fitted estimator."""
    return train_model(data, symbol, **kwargs)["model"].classifier


def _safe_symbol(symbol: str) -> str:
    safe = "".join(
        character if character.isalnum() or character in "._-" else "_"
        for character in symbol.strip().upper()
    )
    if not safe or safe in {".", ".."}:
        raise ValueError("A valid stock symbol is required.")
    return safe
