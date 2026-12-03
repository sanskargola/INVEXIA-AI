"""SVM feature scaling inputs and next-session classification labels."""

import numpy as np
import pandas as pd

from .._market_features import prepare_market_features, prepare_next_return
from .config import FEATURES


def prepare_features(data: pd.DataFrame) -> pd.DataFrame:
    return prepare_market_features(data).loc[:, FEATURES].replace([np.inf, -np.inf], np.nan)


def create_labels(data: pd.DataFrame, down_threshold: float = -0.002,
                  up_threshold: float = 0.002,
                  features: pd.DataFrame | None = None) -> pd.Series:
    if not np.isfinite(down_threshold) or not np.isfinite(up_threshold):
        raise ValueError("Classification thresholds must be finite.")
    if down_threshold >= up_threshold:
        raise ValueError("down_threshold must be less than up_threshold.")
    returns = prepare_next_return(data, features)
    labels = pd.Series(np.nan, index=returns.index, name="Next Day Direction")
    labels.loc[returns < down_threshold] = 0
    labels.loc[(returns >= down_threshold) & (returns <= up_threshold)] = 1
    labels.loc[returns > up_threshold] = 2
    return labels


def create_regression_target(data: pd.DataFrame, features: pd.DataFrame | None = None) -> pd.Series:
    return prepare_next_return(data, features)


def scale_features(train, validation=None, test=None):
    """Fit median imputation and standard scaling on training rows only."""
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import StandardScaler

    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    scaler = StandardScaler()
    train_scaled = scaler.fit_transform(imputer.fit_transform(train))
    values = [train_scaled]
    for frame in (validation, test):
        values.append(None if frame is None else scaler.transform(imputer.transform(frame)))
    return {"imputer": imputer, "scaler": scaler, "train": values[0],
            "validation": values[1], "test": values[2]}
