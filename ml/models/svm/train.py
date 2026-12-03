"""Chronological SVC kernel selection and optional SVR training."""

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional, Sequence

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC, SVR
from sklearn.metrics import f1_score, mean_absolute_error

from .config import CLASS_NAMES, DOWN_THRESHOLD, MIN_TRAINING_ROWS, MODEL_NAME, MODEL_VERSION, SAVED_MODELS_DIR, UP_THRESHOLD
from .evaluate import evaluate_model
from .model import SVMBundle, save_model
from .preprocess import create_labels, create_regression_target, prepare_features

logger = logging.getLogger(__name__)
DEFAULT_GRID = [
    {"kernel": "linear", "C": 1.0},
    {"kernel": "rbf", "C": 1.0, "gamma": "scale"},
    {"kernel": "poly", "C": 1.0, "gamma": "scale", "degree": 2},
]


def _safe_symbol(symbol: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", symbol.strip().upper())
    if not safe or safe in {".", ".."}:
        raise ValueError("A valid stock symbol is required.")
    return safe


def _split(n):
    if n < MIN_TRAINING_ROWS:
        raise ValueError(f"At least {MIN_TRAINING_ROWS} labeled observations are required.")
    a, b = int(n * .70), int(n * .85)
    slices = (slice(0, a - 1), slice(a, b - 1), slice(b, n))
    if min(slices[0].stop, slices[1].stop-slices[1].start, slices[2].stop-slices[2].start) < 2:
        raise ValueError("Not enough samples after purging next-day split boundaries.")
    return slices


def _pipe(estimator, params):
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("scaler", StandardScaler()),
        ("model", estimator(**params)),
    ])


def tune_hyperparameters(features, labels, parameter_grid=None, class_weight="balanced"):
    """Select SVC parameters using a chronological train/validation split."""
    valid = labels.notna()
    x, y = features.loc[valid], labels.loc[valid].astype(int)
    train, validation, _ = _split(len(y))
    best, params_best, score_best = None, None, -np.inf
    for params in parameter_grid or DEFAULT_GRID:
        candidate = _pipe(SVC, {"class_weight": class_weight, **params})
        candidate.fit(x.iloc[train], y.iloc[train])
        score = f1_score(y.iloc[validation], candidate.predict(x.iloc[validation]),
                         average="macro", zero_division=0)
        if score > score_best:
            best, params_best, score_best = candidate, dict(params), score
    if best is None:
        raise ValueError("No SVC parameter candidates were provided.")
    return best, params_best, float(score_best)


def train_classifier(features, labels, parameter_grid=None, class_weight="balanced"):
    return tune_hyperparameters(features, labels, parameter_grid, class_weight)[0]


def _tune_regressor(features, target, parameter_grid=None):
    """Tune SVR C/kernel/gamma/degree on chronological validation data."""
    valid = target.notna() & np.isfinite(target)
    x, y = features.loc[valid], target.loc[valid].astype(float)
    train, validation, _ = _split(len(y))
    grid = parameter_grid or [
        {"kernel": "linear", "C": 1.0, "epsilon": 0.01},
        {"kernel": "rbf", "C": 1.0, "gamma": "scale", "epsilon": 0.01},
        {"kernel": "poly", "C": 1.0, "gamma": "scale", "degree": 2, "epsilon": 0.01},
    ]
    best, params, score = None, None, np.inf
    for config in grid:
        candidate = _pipe(SVR, config)
        candidate.fit(x.iloc[train], y.iloc[train])
        current = mean_absolute_error(y.iloc[validation], candidate.predict(x.iloc[validation]))
        if current < score:
            best, params, score = candidate, dict(config), current
    if best is None:
        raise ValueError("No SVR parameter candidates were provided.")
    return best, params, float(score)


def train_regressor(features, target, parameter_grid=None):
    """Fit an SVR pipeline selected on a chronological validation window."""
    return _tune_regressor(features, target, parameter_grid)[0]


def train_model(data: pd.DataFrame, symbol: str, output_dir: Optional[str | Path] = None,
                *, down_threshold: float = DOWN_THRESHOLD, up_threshold: float = UP_THRESHOLD,
                classification_param_grid: Optional[Sequence[Mapping[str, Any]]] = None,
                regression_param_grid: Optional[Sequence[Mapping[str, Any]]] = None,
                class_weight="balanced", train_svr: bool = True):
    if not symbol or not symbol.strip():
        raise ValueError("A stock symbol is required.")
    features = prepare_features(data)
    labels = create_labels(data, down_threshold, up_threshold, features)
    returns = create_regression_target(data, features)
    valid = labels.notna() & returns.notna() & np.isfinite(returns)
    x, y_cls, y_reg = features.loc[valid], labels.loc[valid].astype(int), returns.loc[valid].astype(float)
    tr, va, te = _split(len(x))
    if len(np.unique(y_cls.iloc[tr])) < 2:
        raise ValueError("Training data has fewer than two classes; revise thresholds or add varied data.")
    cls, cls_params, cls_score = tune_hyperparameters(
        x, y_cls, classification_param_grid, class_weight
    )
    training_majority_class = int(np.bincount(y_cls.iloc[tr].to_numpy(), minlength=3).argmax())
    reg, reg_params, reg_score = (_tune_regressor(x, y_reg, regression_param_grid)
                                  if train_svr else (None, None, None))
    bundle = SVMBundle(cls, reg, tuple(x.columns), symbol.strip().upper(), {**CLASS_NAMES})
    validation = {"classification": evaluate_model(
        cls, x.iloc[va], y_cls.iloc[va], baseline_class=training_majority_class
    )}
    test = {"classification": evaluate_model(
        cls, x.iloc[te], y_cls.iloc[te], baseline_class=training_majority_class
    )}
    if reg is not None:
        validation["regression"] = evaluate_model(reg, x.iloc[va], y_reg.iloc[va], "regression")
        test["regression"] = evaluate_model(reg, x.iloc[te], y_reg.iloc[te], "regression")
    out = Path(output_dir) if output_dir else SAVED_MODELS_DIR
    out.mkdir(parents=True, exist_ok=True)
    artifact = save_model(bundle, out / f"{_safe_symbol(symbol)}.joblib")
    report = {
        "symbol": bundle.symbol, "model_name": MODEL_NAME, "model_version": MODEL_VERSION,
        "split": {"strategy": "chronological", "train_fraction": .70,
                  "validation_fraction": .15, "test_fraction": .15,
                  "train_samples": tr.stop, "validation_samples": va.stop-va.start,
                  "test_samples": te.stop-te.start, "boundary_purged_samples": 2},
        "selected_parameters": {"classification": cls_params, "regression": reg_params},
        "validation": validation, "test": test,
        "validation_macro_f1": cls_score, "validation_svr_mae": reg_score,
        "artifact_path": str(artifact),
        "evaluation_timestamp": datetime.now(timezone.utc).isoformat(),
    }
    (out / f"{_safe_symbol(symbol)}_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return {"model": bundle, "evaluation": report}
