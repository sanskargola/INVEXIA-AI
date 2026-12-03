"""Sequence construction and training-only scaling helpers for Transformer."""

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

from .preprocess import prepare_features, prepare_target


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
    aligned_target = target.reindex(features.index)
    values = features.to_numpy(dtype=float)
    labels = aligned_target.to_numpy(dtype=float)
    sequences, sequence_targets, anchors = [], [], []
    for anchor in range(sequence_length - 1, len(features)):
        if not np.isfinite(labels[anchor]):
            continue
        sequences.append(values[anchor - sequence_length + 1 : anchor + 1])
        sequence_targets.append(labels[anchor])
        anchors.append(anchor)
    if not sequences:
        raise ValueError("No complete sequences with valid next-session targets.")
    result = np.asarray(sequences, dtype=np.float32), np.asarray(
        sequence_targets, dtype=np.float32
    )
    if return_indices:
        return (*result, np.asarray(anchors))
    return result


def scale_features(features: pd.DataFrame, train_rows: int):
    """Fit median imputation/scaling on the leading training rows only."""
    if train_rows < 1 or train_rows > len(features):
        raise ValueError("train_rows must identify a non-empty training prefix.")
    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    scaler = StandardScaler()
    scaler.fit(imputer.fit_transform(features.iloc[:train_rows]))
    transformed = scaler.transform(imputer.transform(features))
    return transformed, {
        "imputer": imputer,
        "scaler": scaler,
        "train_rows": train_rows,
    }


__all__ = ["create_sequences", "prepare_data", "scale_features"]
