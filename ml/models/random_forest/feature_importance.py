"""Feature importance reports for Random Forest models."""

from typing import Any

import pandas as pd


def calculate_feature_importance(model: Any, feature_names=None) -> pd.DataFrame:
    """Return impurity importance ranked descending (not causal attribution)."""
    pipeline_names = getattr(model, "feature_names_in_", None)
    if hasattr(model, "named_steps"):
        estimator = model.named_steps.get("forest")
        if estimator is None:
            raise TypeError("The provided pipeline does not contain a forest step.")
        model = estimator
    if not hasattr(model, "feature_importances_"):
        raise TypeError("The provided estimator has no feature_importances_.")
    names = feature_names if feature_names is not None else (
        pipeline_names if pipeline_names is not None else getattr(model, "feature_names_in_", None)
    )
    if names is None:
        raise ValueError("Feature names are unavailable; fit the model on a DataFrame.")
    return (
        pd.DataFrame({"feature": names, "importance": model.feature_importances_})
        .sort_values("importance", ascending=False, ignore_index=True)
    )


def summarize_feature_importance(importance: pd.DataFrame) -> dict[str, float]:
    """Aggregate impurity importance by broad indicator groups, not causality."""
    groups = {
        "RSI": ("RSI",),
        "MACD": ("MACD",),
        "EMA": ("EMA",),
        "Volume": ("Volume",),
        "Volatility": ("Volatility", "ATR"),
        "Price and bands": ("Open", "High", "Low", "Close", "SMA", "Bollinger"),
    }
    return {
        group: float(
            importance.loc[
                importance["feature"].map(
                    lambda feature: any(token in feature for token in tokens)
                ),
                "importance",
            ].sum()
        )
        for group, tokens in groups.items()
    }
