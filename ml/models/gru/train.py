"""Chronological GRU training workflow."""

from pathlib import Path
from typing import Any, Optional

import pandas as pd

from .._sequence_forecasting import train_forecaster
from .config import GRUConfig


def train_model(
    data: pd.DataFrame,
    symbol: str,
    output_dir: Optional[str | Path] = None,
    config: Optional[GRUConfig] = None,
) -> dict[str, Any]:
    """Train a GRU with validation early stopping and a saved checkpoint."""
    return train_forecaster(
        data, symbol, "gru", config or GRUConfig(), output_dir=output_dir
    )
