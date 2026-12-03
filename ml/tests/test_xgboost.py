"""Tests for causal features, targets, and XGBoost forecasting."""

import importlib.util

import numpy as np
import pandas as pd
import pytest

from ml.models.xgboost import (
    evaluate_model,
    load_model,
    predict_stock,
    prepare_classification_target,
    prepare_features,
    prepare_target,
    train_model,
)


def market_data(rows: int = 150) -> pd.DataFrame:
    index = pd.bdate_range("2024-01-01", periods=rows)
    steps = np.arange(rows)
    close = 100 + 0.04 * steps + 1.5 * np.sin(steps / 3) + 0.5 * np.sin(steps / 8)
    return pd.DataFrame(
        {
            "Open": close - 0.2,
            "High": close + 1,
            "Low": close - 1,
            "Close": close,
            "Volume": 100_000 + (steps % 17) * 1_000,
            "Adjusted Close": close - 0.05,
        },
        index=index,
    )


def test_features_are_causal_and_vwap_is_trailing() -> None:
    data = market_data(80)
    features = prepare_features(data)
    target = prepare_target(data, features)
    expected_typical = (
        data["High"].iloc[60:80]
        + data["Low"].iloc[60:80]
        + data["Close"].iloc[60:80]
    ) / 3
    expected_vwap = (
        expected_typical.mul(data["Volume"].iloc[60:80]).sum()
        / data["Volume"].iloc[60:80].sum()
    )

    assert features.loc[data.index[20], "SMA 5"] == pytest.approx(
        data["Close"].iloc[16:21].mean()
    )
    assert features.loc[data.index[79], "VWAP"] == pytest.approx(expected_vwap)
    assert "Adjusted Close" in features
    assert target.iloc[0] == pytest.approx(
        data["Close"].iloc[1] / data["Close"].iloc[0] - 1
    )
    assert pd.isna(target.iloc[-1])

    changed_future = data.copy()
    changed_future.iloc[-1, changed_future.columns.get_loc("Close")] *= 2
    changed_features = prepare_features(changed_future)
    pd.testing.assert_frame_equal(
        features.iloc[:-1], changed_features.iloc[:-1], check_names=False
    )


def test_three_way_target_thresholds_and_validation() -> None:
    data = market_data(10)
    data["Close"] = [100, 98, 98.5, 100, 100.5, 100, 101.5, 100, 100.5, 100.4]
    data["Open"] = data["Close"]
    data["High"] = data["Close"] + 1
    data["Low"] = data["Close"] - 1
    labels = prepare_classification_target(
        data, down_threshold=-0.01, up_threshold=0.01
    )
    assert labels.iloc[0] == 0
    assert labels.iloc[1] == 1
    assert labels.iloc[2] == 2
    assert pd.isna(labels.iloc[-1])
    with pytest.raises(ValueError, match="less than"):
        prepare_classification_target(data, down_threshold=0.02, up_threshold=0.01)


def test_threshold_boundaries_are_neutral():
    data = market_data(5)
    data["Close"] = [100.0, 75.0, 93.75, 100.0, 100.0]
    data["Open"] = data["Close"]
    data["High"] = data["Close"] + 1
    data["Low"] = data["Close"] - 1
    labels = prepare_classification_target(
        data, down_threshold=-0.25, up_threshold=0.25
    )
    assert labels.iloc[0] == 1
    assert labels.iloc[1] == 1


def test_bad_input_and_lazy_optional_dependency_behavior() -> None:
    with pytest.raises(ValueError, match="required market-data columns"):
        prepare_features(pd.DataFrame({"Close": [10]}))
    if importlib.util.find_spec("xgboost") is None:
        with pytest.raises(ImportError, match="pip install xgboost"):
            train_model(market_data(), "TEST", output_dir="unused-model-output")


def test_training_evaluation_persistence_and_prediction(tmp_path) -> None:
    pytest.importorskip("xgboost")
    result = train_model(
        market_data(),
        "TEST",
        output_dir=tmp_path,
        down_threshold=-0.0025,
        up_threshold=0.0025,
        regression_param_grid=[
            {"n_estimators": 35, "max_depth": 2, "learning_rate": 0.1}
        ],
        classification_param_grid=[
            {"n_estimators": 35, "max_depth": 2, "learning_rate": 0.1}
        ],
        early_stopping_rounds=5,
    )
    bundle = result["model"]
    evaluation = result["evaluation"]
    assert evaluation["split"]["strategy"] == "chronological"
    assert evaluation["split"]["boundary_purged_samples"] == 2
    assert evaluation["parameter_selection"]["selected_regression"]["params"]
    assert evaluation["parameter_selection"]["selected_classification"]["params"]
    assert evaluation["parameter_selection"]["selected_regression"]["early_stopping_used"]
    assert "zero_return_baseline" in evaluation["test"]["regression"]
    assert "majority_class_baseline" in evaluation["test"]["classification"]
    assert set(evaluation["feature_importance"]["regression"]) == {
        "gain",
        "weight",
        "cover",
    }

    loaded = load_model("TEST", path=tmp_path / "TEST.joblib")
    prediction = predict_stock(market_data(), "TEST", model=loaded)
    assert prediction["status"] == "success"
    assert prediction["predicted_close"] == pytest.approx(
        prediction["current_close"] * (1 + prediction["predicted_return"])
    )
    assert prediction["predicted_class"] in {"DOWN", "NEUTRAL", "UP"}
    assert prediction["class_probabilities"]

    features = prepare_features(market_data())
    regression_target = prepare_target(market_data(), features)
    classification_target = prepare_classification_target(
        market_data(), features=features
    )
    report = evaluate_model(
        loaded,
        features.iloc[-8:],
        regression_target.iloc[-8:],
        classification_target.iloc[-8:],
    )
    assert report["regression"]["sample_count"] == 7
    assert report["classification"]["sample_count"] == 7


def test_prediction_does_not_invent_missing_artifacts(tmp_path) -> None:
    if importlib.util.find_spec("xgboost") is None:
        pytest.skip("XGBoost is required to load a serialized model.")
    with pytest.raises(FileNotFoundError):
        predict_stock(
            market_data(),
            "UNKNOWN",
            model_path=tmp_path / "UNKNOWN.joblib",
        )
