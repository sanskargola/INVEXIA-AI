"""Transformer checkpoint, prediction, and model-information interfaces."""

from pathlib import Path
from typing import Any, Optional

import pandas as pd

from .._sequence_forecasting import (
    SequenceForecastBundle,
    get_model_information as _get_model_information,
    load_model as _load_model,
    predict_stock as _predict_stock,
    save_model as _save_model,
)

TransformerForecastBundle = SequenceForecastBundle


def build_model(feature_count: int, config: dict[str, Any]):
    from .network import build_network

    return build_network(feature_count, config)


def _check_model(model: TransformerForecastBundle) -> None:
    if not isinstance(model, SequenceForecastBundle) or model.architecture != "transformer":
        raise TypeError("model must be a trained TransformerForecastBundle.")


def save_model(
    model: TransformerForecastBundle, path: Optional[str | Path] = None
) -> Path:
    _check_model(model)
    return _save_model(model, path)


def load_model(
    symbol: str,
    path: Optional[str | Path] = None,
    device: str = "auto",
) -> TransformerForecastBundle:
    return _load_model(symbol, "transformer", path=path, device=device)


def predict_stock(
    data: pd.DataFrame,
    symbol: str,
    model: Optional[TransformerForecastBundle] = None,
    model_path: Optional[str | Path] = None,
    device: str = "auto",
) -> dict[str, Any]:
    if model is not None:
        _check_model(model)
    return _predict_stock(
        data,
        symbol,
        "transformer",
        model=model,
        model_path=model_path,
        device=device,
    )


def get_model_information(
    model: Optional[TransformerForecastBundle] = None, symbol: Optional[str] = None
) -> dict[str, Any]:
    if model is not None:
        _check_model(model)
    return _get_model_information("transformer", model=model, symbol=symbol)
