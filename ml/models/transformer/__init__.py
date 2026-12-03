"""Transformer encoder stock-return forecasting package."""

from .config import TransformerConfig
from .evaluate import compare_with_lstm, evaluate_model, plot_history, plot_training_history
from .model import (
    TransformerForecastBundle,
    build_model,
    get_model_information,
    load_model,
    predict_stock,
    save_model,
)
from .preprocess import prepare_features, prepare_target
from .positional_encoding import positional_encoding
from .sequence_generator import create_sequences, prepare_data, scale_features
from .train import train_model

__all__ = [
    "TransformerConfig",
    "TransformerForecastBundle",
    "build_model",
    "create_sequences",
    "compare_with_lstm",
    "evaluate_model",
    "get_model_information",
    "load_model",
    "plot_history",
    "plot_training_history",
    "predict_stock",
    "prepare_features",
    "prepare_data",
    "positional_encoding",
    "prepare_target",
    "save_model",
    "scale_features",
    "train_model",
]
