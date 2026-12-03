"""GRU stock-return forecasting package."""

from .config import GRUConfig
from .evaluate import evaluate_model, plot_history, plot_training_history
from .model import (
    GRUForecastBundle,
    build_model,
    get_model_information,
    load_model,
    predict_stock,
    save_model,
)
from .preprocess import prepare_features, prepare_target
from .sequence_generator import create_sequences, prepare_data, scale_features
from .train import train_model

__all__ = [
    "GRUConfig",
    "GRUForecastBundle",
    "build_model",
    "create_sequences",
    "evaluate_model",
    "get_model_information",
    "load_model",
    "plot_history",
    "plot_training_history",
    "predict_stock",
    "prepare_features",
    "prepare_data",
    "prepare_target",
    "save_model",
    "scale_features",
    "train_model",
]
