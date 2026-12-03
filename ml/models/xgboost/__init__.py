"""Independent XGBoost forecasting for next-session returns and direction.

Importing this package does not import the optional ``xgboost`` dependency.
Training or loading artifacts requires it; preprocessing remains usable without
the dependency installed.
"""

from .evaluate import evaluate_classification, evaluate_model, evaluate_regression
from .model import (
    XGBoostBundle,
    explain_with_shap,
    get_feature_importance,
    get_model_information,
    load_model,
    predict_stock,
    save_model,
)
from .preprocess import (
    prepare_classification_target,
    create_targets,
    prepare_features,
    prepare_target,
)
from .train import train_classifier, train_model, train_regressor, tune_hyperparameters

__all__ = [
    "XGBoostBundle",
    "create_targets",
    "evaluate_model",
    "evaluate_classification",
    "evaluate_regression",
    "explain_with_shap",
    "get_feature_importance",
    "get_model_information",
    "load_model",
    "predict_stock",
    "prepare_classification_target",
    "prepare_features",
    "prepare_target",
    "save_model",
    "train_model",
    "train_classifier",
    "train_regressor",
    "tune_hyperparameters",
]
