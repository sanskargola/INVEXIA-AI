"""Chronological Transformer encoder training workflow."""

from pathlib import Path
from typing import Any, Optional

import pandas as pd

from .._sequence_forecasting import train_forecaster
from .config import TransformerConfig


def train_model(
    data: pd.DataFrame,
    symbol: str,
    output_dir: Optional[str | Path] = None,
    config: Optional[TransformerConfig] = None,
) -> dict[str, Any]:
    """Train an encoder with validation early stopping and a saved checkpoint."""
    return train_forecaster(
        data,
        symbol,
        "transformer",
        config or TransformerConfig(),
        output_dir=output_dir,
    )
