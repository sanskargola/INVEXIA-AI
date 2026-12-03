"""SVM scaling, chronological tuning, persistence, and inference tests."""

import json

import numpy as np
import pandas as pd
import pytest

from ml.models.svm import (
    create_labels, load_model, predict_stock, prepare_features,
    scale_features, train_model,
)


def market_data(rows=150):
    idx = pd.bdate_range("2024-01-01", periods=rows)
    steps = np.arange(rows)
    close = 150 + .08 * steps + 1.7 * np.sin(steps / 3)
    return pd.DataFrame({
        "Open": close - .2, "High": close + 1, "Low": close - 1,
        "Close": close, "Volume": 75_000 + (steps % 19) * 800,
    }, index=idx)


def test_features_targets_causal_and_scaling_fit_train_only():
    data = market_data(80)
    features = prepare_features(data)
    labels = create_labels(data, features=features)
    assert pd.isna(labels.iloc[-1])
    changed = data.copy()
    changed.iloc[-1, changed.columns.get_loc("Close")] *= 2
    pd.testing.assert_frame_equal(features.iloc[:-1], prepare_features(changed).iloc[:-1])
    scaled = scale_features(features.iloc[:45], features.iloc[45:])
    assert scaled["scaler"].n_samples_seen_ == 45
    assert scaled["validation"].shape[0] == 35


def test_label_threshold_boundaries_are_neutral():
    data = market_data(5)
    data["Close"] = [100.0, 75.0, 93.75, 100.0, 100.0]
    data["Open"] = data["Close"]
    data["High"] = data["Close"] + 1
    data["Low"] = data["Close"] - 1
    labels = create_labels(data, down_threshold=-0.25, up_threshold=0.25)
    assert labels.iloc[0] == 1
    assert labels.iloc[1] == 1


def test_svm_train_predict_save_and_report(tmp_path):
    config = [{"kernel": "linear", "C": .5}, {"kernel": "rbf", "C": 1, "gamma": "scale"}]
    result = train_model(
        market_data(), "INFY", output_dir=tmp_path,
        classification_param_grid=config,
        regression_param_grid=[{"kernel": "linear", "C": .5, "epsilon": .01}],
    )
    report = result["evaluation"]
    assert report["split"]["strategy"] == "chronological"
    assert report["split"]["boundary_purged_samples"] == 2
    assert "confusion_matrix" in report["test"]["classification"]
    assert "zero_return_baseline" in report["test"]["regression"]
    assert json.loads((tmp_path / "INFY_evaluation.json").read_text())["symbol"] == "INFY"
    model = load_model("INFY", tmp_path / "INFY.joblib")
    prediction = predict_stock(market_data(), "INFY", model=model)
    assert prediction["status"] == "success"
    assert prediction["class_probabilities"] is None
    assert prediction["predicted_direction"] in {"UP", "DOWN", "NEUTRAL"}
    assert prediction["predicted_close"] == pytest.approx(
        prediction["current_close"] * (1 + prediction["predicted_return"])
    )


def test_missing_model_and_invalid_inputs_fail(tmp_path):
    with pytest.raises(FileNotFoundError):
        predict_stock(market_data(), "UNKNOWN", model_path=tmp_path / "missing.joblib")
    with pytest.raises(ValueError, match="required market-data columns"):
        prepare_features(pd.DataFrame({"Close": [10]}))
