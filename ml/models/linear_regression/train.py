"""Chronological training workflow for the stock-return model."""

import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .config import MIN_TRAINING_ROWS, MODEL_NAME, MODEL_VERSION, SAVED_MODELS_DIR
from .evaluate import evaluate_model
from .model import LinearRegressionBundle, save_model
from .preprocess import prepare_features, prepare_target

logger = logging.getLogger(__name__)


def train_model(
    data: pd.DataFrame,
    symbol: str,
    output_dir: Optional[str | Path] = None,
) -> dict[str, Any]:
    """Fit on the first 70% and evaluate separately on the next 15% and final 15%."""
    if not symbol or not symbol.strip():
        raise ValueError("A stock symbol is required for training.")
    features = prepare_features(data)
    target = prepare_target(data, features)
    valid_target = target.notna() & np.isfinite(target)
    features = features.loc[valid_target]
    target = target.loc[valid_target].astype(float)

    sample_count = len(target)
    if sample_count < MIN_TRAINING_ROWS:
        raise ValueError(
            f"At least {MIN_TRAINING_ROWS} labeled observations are required; "
            f"received {sample_count}."
        )

    train_end = int(sample_count * 0.70)
    validation_end = int(sample_count * 0.85)
    if train_end < 2 or validation_end - train_end < 2 or sample_count - validation_end < 2:
        raise ValueError("Not enough samples for non-empty 70/15/15 chronological splits.")

    # Purge the final sample in each pre-test partition so its next-day label
    # cannot consume the first close from the following chronological partition.
    train_x, train_y = features.iloc[: train_end - 1], target.iloc[: train_end - 1]
    validation_x = features.iloc[train_end : validation_end - 1]
    validation_y = target.iloc[train_end : validation_end - 1]
    test_x, test_y = features.iloc[validation_end:], target.iloc[validation_end:]

    if len(train_y) < 2 or len(validation_y) < 2 or len(test_y) < 2:
        raise ValueError(
            "Not enough samples after purging next-day labels at split boundaries."
        )

    estimator = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
            ("scaler", StandardScaler()),
            ("regressor", LinearRegression()),
        ]
    )
    estimator.fit(train_x, train_y)
    bundle = LinearRegressionBundle(
        estimator=estimator,
        feature_columns=tuple(features.columns),
        symbol=symbol.strip().upper(),
    )

    validation_metrics = evaluate_model(bundle, validation_x, validation_y)
    test_metrics = evaluate_model(bundle, test_x, test_y)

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
            "train_samples": int(len(train_y)),
            "validation_samples": int(len(validation_y)),
            "test_samples": int(len(test_y)),
            "boundary_purged_samples": 2,
        },
        "validation": validation_metrics,
        "test": test_metrics,
        "artifact_path": str(artifact_path),
        "evaluation_timestamp": datetime.now(timezone.utc).isoformat(),
    }
    report_path = destination / f"{_safe_symbol(symbol)}_evaluation.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info("Saved evaluation report to %s", report_path)
    return {"model": bundle, "evaluation": report}


def _safe_symbol(symbol: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", symbol.strip().upper())
    if not safe or safe in {".", ".."}:
        raise ValueError("A valid stock symbol is required.")
    return safe
