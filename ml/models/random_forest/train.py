"""Chronological Random Forest regressor/classifier training."""

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.metrics import f1_score, mean_absolute_error

from .config import (
    CLASS_NAMES, DOWN_THRESHOLD, MIN_TRAINING_ROWS, MODEL_NAME, MODEL_VERSION,
    SAVED_MODELS_DIR, UP_THRESHOLD,
)
from .evaluate import evaluate_classification, evaluate_regression
from .feature_importance import calculate_feature_importance, summarize_feature_importance
from .model import RandomForestBundle, save_model
from .preprocess import create_classification_target, create_regression_target, prepare_features

logger = logging.getLogger(__name__)


def _safe_symbol(symbol: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", symbol.strip().upper())
    if not safe or safe in {".", ".."}:
        raise ValueError("A valid stock symbol is required.")
    return safe


def _default_grid() -> list[dict[str, Any]]:
    return [
        {"n_estimators": 120, "max_depth": None, "min_samples_split": 2,
         "min_samples_leaf": 1, "max_features": "sqrt"},
        {"n_estimators": 160, "max_depth": 8, "min_samples_split": 4,
         "min_samples_leaf": 2, "max_features": 0.8},
    ]


def _chronological_slices(n: int):
    if n < MIN_TRAINING_ROWS:
        raise ValueError(f"At least {MIN_TRAINING_ROWS} labeled observations are required.")
    a, b = int(n * .70), int(n * .85)
    train, validation, test = slice(0, a - 1), slice(a, b - 1), slice(b, n)
    if min(train.stop, validation.stop - validation.start, test.stop - test.start) < 2:
        raise ValueError("Not enough samples after purging next-day split boundaries.")
    return train, validation, test


def _pipeline(kind: str, params: Mapping[str, Any], seed: int, class_weight=None):
    estimator_cls = RandomForestRegressor if kind == "regression" else RandomForestClassifier
    defaults = {"n_estimators": 160, "max_depth": None, "min_samples_split": 2,
                "min_samples_leaf": 1, "max_features": "sqrt",
                "random_state": seed, "n_jobs": -1}
    if kind == "classification":
        defaults["class_weight"] = class_weight or "balanced"
    defaults.update(params)
    return Pipeline([("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
                     ("forest", estimator_cls(**defaults))])


def train_regression_model(features, target, parameter_grid=None, random_state=42):
    """Select a regression forest using the chronological validation partition."""
    valid = target.notna() & np.isfinite(target)
    x, y = features.loc[valid], target.loc[valid].astype(float)
    train, validation, _ = _chronological_slices(len(y))
    best, params_best, score_best = None, None, np.inf
    for params in parameter_grid or _default_grid():
        candidate = _pipeline("regression", params, random_state)
        candidate.fit(x.iloc[train], y.iloc[train])
        score = mean_absolute_error(y.iloc[validation], candidate.predict(x.iloc[validation]))
        if score < score_best:
            best, params_best, score_best = candidate, dict(params), score
    if best is None:
        raise ValueError("No Random Forest regression parameter candidates were provided.")
    return best


def train_classification_model(features, target, parameter_grid=None, random_state=42,
                               class_weight="balanced"):
    """Train an independent direction classifier from prepared features/labels."""
    if len(features) != len(target):
        raise ValueError("features and target must have matching rows.")
    valid = target.notna()
    x, y = features.loc[valid], target.loc[valid].astype(int)
    train, validation, _ = _chronological_slices(len(y))
    grid = parameter_grid or _default_grid()
    best, best_score = None, -np.inf
    for params in grid:
        candidate = _pipeline("classification", params, random_state, class_weight)
        candidate.fit(x.iloc[train], y.iloc[train])
        score = f1_score(y.iloc[validation], candidate.predict(x.iloc[validation]),
                         average="macro", zero_division=0)
        if score > best_score:
            best, best_score = candidate, score
    if best is None:
        raise ValueError("No valid Random Forest classifier candidate.")
    return best


def train_model(data: pd.DataFrame, symbol: str, output_dir: Optional[str | Path] = None,
                *, down_threshold: float = DOWN_THRESHOLD, up_threshold: float = UP_THRESHOLD,
                regression_param_grid: Optional[Sequence[Mapping[str, Any]]] = None,
                classification_param_grid: Optional[Sequence[Mapping[str, Any]]] = None,
                random_state: int = 42, class_weight: Any = "balanced") -> dict[str, Any]:
    if not symbol or not symbol.strip():
        raise ValueError("A stock symbol is required.")
    features = prepare_features(data)
    reg_target = create_regression_target(data, features)
    cls_target = create_classification_target(data, down_threshold, up_threshold, features)
    valid = reg_target.notna() & np.isfinite(reg_target) & cls_target.notna()
    x = features.loc[valid]
    yr = reg_target.loc[valid].astype(float)
    yc = cls_target.loc[valid].astype(int)
    train, val, test = _chronological_slices(len(x))

    def select(kind, target, grid):
        best, best_params, score = None, None, -np.inf
        metric_best = np.inf
        for params in grid or _default_grid():
            candidate = _pipeline(kind, params, random_state, class_weight)
            candidate.fit(x.iloc[train], target.iloc[train])
            predictions = candidate.predict(x.iloc[val])
            metric = (mean_absolute_error(target.iloc[val], predictions)
                      if kind == "regression"
                      else f1_score(target.iloc[val], predictions, average="macro", zero_division=0))
            better = metric < metric_best if kind == "regression" else metric > score
            if better:
                best, best_params = candidate, dict(params)
                if kind == "regression":
                    metric_best = metric
                else:
                    score = metric
        if best is None:
            raise ValueError(f"No valid {kind} model configuration.")
        return best, best_params

    reg, reg_params = select("regression", yr, regression_param_grid)
    clf, clf_params = select("classification", yc, classification_param_grid)
    training_majority_class = int(np.bincount(yc.iloc[train].to_numpy(), minlength=3).argmax())
    bundle = RandomForestBundle(
        regressor=reg, classifier=clf, feature_columns=tuple(x.columns),
        symbol=symbol.strip().upper(), down_threshold=down_threshold, up_threshold=up_threshold,
        majority_class=int(np.bincount(yc.iloc[train].to_numpy(), minlength=3).argmax()),
    )
    val_report = {
        "regression": evaluate_regression(reg, x.iloc[val], yr.iloc[val]),
        "classification": evaluate_classification(
            clf, x.iloc[val], yc.iloc[val], training_majority_class
        ),
    }
    test_report = {
        "regression": evaluate_regression(reg, x.iloc[test], yr.iloc[test]),
        "classification": evaluate_classification(
            clf, x.iloc[test], yc.iloc[test], training_majority_class
        ),
    }
    importance = {
        "regression": calculate_feature_importance(
            reg.named_steps["forest"], x.columns
        ).to_dict("records"),
        "classification": calculate_feature_importance(
            clf.named_steps["forest"], x.columns
        ).to_dict("records"),
    }
    group_importance = {
        "regression": summarize_feature_importance(
            calculate_feature_importance(reg.named_steps["forest"], x.columns)
        ),
        "classification": summarize_feature_importance(
            calculate_feature_importance(clf.named_steps["forest"], x.columns)
        ),
    }
    out = Path(output_dir) if output_dir else SAVED_MODELS_DIR
    out.mkdir(parents=True, exist_ok=True)
    artifact = save_model(bundle, out / f"{_safe_symbol(symbol)}.joblib")
    report = {
        "symbol": bundle.symbol, "model_name": MODEL_NAME, "model_version": MODEL_VERSION,
        "split": {"strategy": "chronological", "train_fraction": .70,
                  "validation_fraction": .15, "test_fraction": .15,
                  "train_samples": train.stop, "validation_samples": val.stop-val.start,
                  "test_samples": test.stop-test.start, "boundary_purged_samples": 2},
        "selected_parameters": {"regression": reg_params, "classification": clf_params},
        "validation": val_report, "test": test_report,
        "feature_importance": importance, "artifact_path": str(artifact),
        "feature_importance_groups": group_importance,
        "evaluation_timestamp": datetime.now(timezone.utc).isoformat(),
    }
    (out / f"{_safe_symbol(symbol)}_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return {"model": bundle, "evaluation": report}


train_regressor = train_regression_model
train_classifier = train_classification_model
