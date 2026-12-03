"""Linear regression stock-return forecasting for INVEXIA."""

from .evaluate import evaluate_model
from .model import (
    LinearRegressionBundle,
    get_model_information,
    load_model,
    predict_stock,
    save_model,
)
from .preprocess import prepare_features, prepare_target
from .train import train_model

__all__ = [
    "LinearRegressionBundle",
    "evaluate_model",
    "get_model_information",
    "load_model",
    "predict_stock",
    "prepare_features",
    "prepare_target",
    "save_model",
    "train_model",
]
