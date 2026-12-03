"""Public XGBoost tree importance reporting API."""

from .model import get_feature_importance

calculate_feature_importance = get_feature_importance

__all__ = ["calculate_feature_importance", "get_feature_importance"]
