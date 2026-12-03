"""Independent SVM classification and optional return regression."""

from .evaluate import evaluate_model
from .model import SVMBundle, load_model, predict_stock, save_model
from .preprocess import create_labels, create_regression_target, prepare_features, scale_features
from .train import train_classifier, train_model, train_regressor, tune_hyperparameters

__all__ = [
    "SVMBundle", "create_labels", "create_regression_target", "evaluate_model",
    "load_model", "predict_stock", "prepare_features", "save_model", "scale_features",
    "train_classifier", "train_model", "train_regressor", "tune_hyperparameters",
]
