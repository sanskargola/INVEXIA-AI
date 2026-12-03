"""Random Forest feature, target, training, and inference tests."""

import json

import numpy as np
import pandas as pd
import pytest

from ml.models.random_forest import (
    calculate_feature_importance,
    create_classification_target,
    create_regression_target,
    load_model,
    predict_stock,
    prepare_features,
    train_model,
)


def market_data(rows=150):
    idx = pd.bdate_range("2024-01-01", periods=rows)
    steps = np.arange(rows)
    close = 100 + .05 * steps + 1.4 * np.sin(steps / 3)
    return pd.DataFrame({
        "Open": close - .1, "High": close + .8, "Low": close - .8,
        "Close": close, "Volume": 100_000 + (steps % 13) * 1_000,
    }, index=idx)


def test_features_and_targets_are_causal_and_aligned():
    data = market_data(80)
    features = prepare_features(data)
    target = create_regression_target(data, features)
    labels = create_classification_target(data, features=features)
    assert target.iloc[0] == pytest.approx(data.Close.iloc[1] / data.Close.iloc[0] - 1)
    assert pd.isna(target.iloc[-1]) and pd.isna(labels.iloc[-1])
    assert set(labels.dropna().unique()) <= {0, 1, 2}
    changed = data.copy()
    changed.iloc[-1, changed.columns.get_loc("Close")] *= 2
    pd.testing.assert_frame_equal(features.iloc[:-1], prepare_features(changed).iloc[:-1])


def test_classification_thresholds_are_neutral_at_either_boundary():
    data = market_data(5)
    data["Close"] = [100.0, 75.0, 93.75, 100.0, 100.0]
    data["Open"] = data["Close"]
    data["High"] = data["Close"] + 1
    data["Low"] = data["Close"] - 1
    labels = create_classification_target(data, down_threshold=-0.25, up_threshold=0.25)
    assert labels.iloc[0] == 1
    assert labels.iloc[1] == 1


def test_training_evaluation_importance_and_prediction(tmp_path):
    result = train_model(
        market_data(), "TCS", output_dir=tmp_path,
        regression_param_grid=[{"n_estimators": 25, "max_depth": 4}],
        classification_param_grid=[{"n_estimators": 25, "max_depth": 4}],
    )
    report = result["evaluation"]
    assert report["split"]["strategy"] == "chronological"
    assert report["split"]["boundary_purged_samples"] == 2
    assert report["test"]["regression"]["zero_return_baseline"]["mae"] >= 0
    assert report["test"]["classification"]["confusion_matrix"]
    assert len(report["feature_importance"]["regression"]) > 0
    assert json.loads((tmp_path / "TCS_evaluation.json").read_text())["symbol"] == "TCS"
    model = load_model("TCS", tmp_path / "TCS.joblib")
    pred = predict_stock(market_data(), "TCS", model=model)
    assert pred["status"] == "success"
    assert pred["predicted_close"] == pytest.approx(
        pred["current_close"] * (1 + pred["predicted_return"])
    )
    assert pred["predicted_direction"] in {"UP", "DOWN", "NEUTRAL"}
    assert calculate_feature_importance(
        model.regressor.named_steps["forest"], model.feature_columns
    ).iloc[0].importance >= 0


def test_invalid_or_untrained_predictions_are_rejected(tmp_path):
    with pytest.raises(FileNotFoundError):
        predict_stock(market_data(), "MISSING", model_path=tmp_path / "absent.joblib")
    with pytest.raises(ValueError, match="required market-data columns"):
        prepare_features(pd.DataFrame({"Close": [1]}))
    with pytest.raises(ValueError, match="At least"):
        train_model(market_data(20), "SHORT", output_dir=tmp_path)
