"""Evaluation and training-history plotting for LSTM models."""

from pathlib import Path
from typing import Any, Optional

import pandas as pd

from .._sequence_forecasting import (
    SequenceForecastBundle,
    evaluate_model as _evaluate_model,
    plot_history as _plot_history,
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
