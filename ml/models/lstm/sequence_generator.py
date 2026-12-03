"""Sequence construction and training-only scaling helpers for LSTM."""

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

from .._sequence_forecasting import prepare_features, prepare_target


def prepare_data(data: pd.DataFrame):
    features = prepare_features(data)
    return features, prepare_target(data, features)


def create_sequences(
    features: pd.DataFrame,
    target: pd.Series,
    sequence_length: int,
    return_indices: bool = False,
):
    if sequence_length < 1:
        raise ValueError("sequence_length must be at least one.")
    aligned = target.reindex(features.index)
    sequences, labels, anchors = [], [], []
    values = features.to_numpy(dtype=float)
    targets = aligned.to_numpy(dtype=float)
    for anchor in range(sequence_length - 1, len(features)):
        if not np.isfinite(targets[anchor]):
            continue
        sequences.append(values[anchor - sequence_length + 1 : anchor + 1])
        labels.append(targets[anchor])
        anchors.append(anchor)
    if not sequences:
        raise ValueError("No complete sequences with valid next-session targets.")
    result = np.asarray(sequences, dtype=np.float32), np.asarray(labels, dtype=np.float32)
    if return_indices:
        return (*result, np.asarray(anchors))
    return result


def scale_features(features: pd.DataFrame, train_rows: int):
    """Fit imputer/scaler on the leading training rows and transform all rows."""
    if train_rows < 1 or train_rows > len(features):
        raise ValueError("train_rows must identify a non-empty training prefix.")
    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    scaler = StandardScaler()
    training = imputer.fit_transform(features.iloc[:train_rows])
    scaler.fit(training)
    transformed = scaler.transform(imputer.transform(features))
    return transformed, {"imputer": imputer, "scaler": scaler, "train_rows": train_rows}
