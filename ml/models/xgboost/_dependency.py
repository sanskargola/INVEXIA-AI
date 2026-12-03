"""Lazy loading for the optional XGBoost runtime dependency."""

import importlib
from types import ModuleType


def require_xgboost() -> ModuleType:
    """Return XGBoost or raise an actionable error when it is unavailable."""
    try:
        return importlib.import_module("xgboost")
    except ImportError as exc:
        raise ImportError(
            "The XGBoost forecasting API requires the optional 'xgboost' "
            "dependency. Install it with `pip install xgboost`."
        ) from exc
