"""Optional SHAP prediction explanation API."""

from .model import explain_with_shap

explain_prediction = explain_with_shap

__all__ = ["explain_prediction", "explain_with_shap"]
