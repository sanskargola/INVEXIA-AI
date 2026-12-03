"""Chronological LSTM training workflow."""

from pathlib import Path
from typing import Any, Optional

import pandas as pd

from .._sequence_forecasting import train_forecaster
from .config import LSTMConfig


def train_model(
    data: pd.DataFrame,
    symbol: str,
    output_dir: Optional[str | Path] = None,
    config: Optional[LSTMConfig] = None,
) -> dict[str, Any]:
    """Train an LSTM with validation early stopping and a saved checkpoint."""
    return train_forecaster(
        data, symbol, "lstm", config or LSTMConfig(), output_dir=output_dir
    )
