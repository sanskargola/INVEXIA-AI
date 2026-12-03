"""Evaluation and training-history plotting for Transformer models."""

from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

from .._sequence_forecasting import (
    SequenceForecastBundle,
    _evaluation_for_indices,
    _make_sequences,
    evaluate_model as _evaluate_model,
    plot_history as _plot_history,
    prepare_features,
    prepare_target,
)
from .model import _check_model


def evaluate_model(
    model: SequenceForecastBundle, data: pd.DataFrame, device: str = "auto"
) -> dict[str, Any]:
    _check_model(model)
    return _evaluate_model(model, data, device=device)


def plot_history(
    model_or_history: SequenceForecastBundle | list[dict[str, float]],
    path: Optional[str | Path] = None,
) -> Any:
    if isinstance(model_or_history, SequenceForecastBundle):
        _check_model(model_or_history)
    return _plot_history(model_or_history, path=path)


plot_training_history = plot_history


def compare_with_lstm(
    transformer_model: SequenceForecastBundle,
    lstm_model: SequenceForecastBundle,
    data: pd.DataFrame,
    device: str = "auto",
) -> dict[str, Any]:
    """Compare two saved models on identical chronological test anchors."""
    from .._sequence_forecasting import SequenceForecastBundle as Bundle

    if not isinstance(transformer_model, Bundle) or transformer_model.architecture != "transformer":
        raise TypeError("transformer_model must be a trained Transformer model.")
    if not isinstance(lstm_model, Bundle) or lstm_model.architecture != "lstm":
        raise TypeError("lstm_model must be a trained LSTM model.")
    if transformer_model.symbol.upper() != lstm_model.symbol.upper():
        raise ValueError("Both models must be trained for the same symbol.")

    features = prepare_features(data)
    target = prepare_target(data, features)
    valid_positions = np.flatnonzero(
        target.notna().to_numpy() & np.isfinite(target.to_numpy(dtype=float))
    )
    if len(valid_positions) < 10:
        raise ValueError("Not enough labeled history for an identical test comparison.")
    test_start = int(len(valid_positions) * 0.85)
    anchors = valid_positions[test_start:]
    results = {}
    for label, model in (("transformer", transformer_model), ("lstm", lstm_model)):
        if model.symbol.upper() != transformer_model.symbol.upper():
            raise ValueError("Model symbols must match.")
        if len(features) < model.sequence_length + 1:
            raise ValueError(f"Insufficient history for {label} sequence length.")
        sequences, labels = _make_sequences(
            features.reindex(columns=model.feature_columns),
            target,
            model.sequence_length,
            model.scaler_mean,
            model.scaler_scale,
        )
        results[label] = _evaluation_for_indices(
            model, sequences, labels, anchors, device
        )
    return {
        "symbol": transformer_model.symbol,
        "test_anchor_count": int(len(anchors)),
        "same_chronological_test_anchors": True,
        "transformer": results["transformer"],
        "lstm": results["lstm"],
    }
