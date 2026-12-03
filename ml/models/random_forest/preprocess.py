"""Random Forest data preparation."""

import numpy as np
import pandas as pd

from .._market_features import prepare_market_features, prepare_next_return
from .config import FEATURES


def prepare_features(data: pd.DataFrame) -> pd.DataFrame:
    """Create the required price, indicator, volume, and volatility features."""
    features = prepare_market_features(data)
    return features.loc[:, FEATURES].replace([np.inf, -np.inf], np.nan)


def create_regression_target(
    data: pd.DataFrame, features: pd.DataFrame | None = None
) -> pd.Series:
    """Create next trading session's percentage return."""
    return prepare_next_return(data, features)


def create_classification_target(
    data: pd.DataFrame,
    down_threshold: float = -0.002,
    up_threshold: float = 0.002,
    features: pd.DataFrame | None = None,
) -> pd.Series:
    """Label next-session returns DOWN=0, NEUTRAL=1, UP=2."""
    if not np.isfinite(down_threshold) or not np.isfinite(up_threshold):
        raise ValueError("Classification thresholds must be finite.")
    if down_threshold >= up_threshold:
        raise ValueError("down_threshold must be less than up_threshold.")
    returns = create_regression_target(data, features)
    labels = pd.Series(np.nan, index=returns.index, name="Next Day Direction")
    labels.loc[returns < down_threshold] = 0
    labels.loc[(returns >= down_threshold) & (returns <= up_threshold)] = 1
    labels.loc[returns > up_threshold] = 2
    return labels

