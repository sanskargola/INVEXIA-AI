"""Unit tests for INVEXIA's Linear Regression forecasting package."""

import json

import numpy as np
import pandas as pd
import pytest

from ml.models.linear_regression import (
    evaluate_model,
    get_model_information,
    load_model,
    predict_stock,
    prepare_features,
    prepare_target,
    train_model,
)


def market_data(rows: int = 120) -> pd.DataFrame:
    index = pd.bdate_range("2024-01-01", periods=rows)
    close = 100 + np.arange(rows) * 0.2 + np.sin(np.arange(rows) / 4)
    return pd.DataFrame(
        {
            "Open": close - 0.2,
            "High": close + 1,
            "Low": close - 1,
            "Close": close,
            "Volume": 100_000 + np.arange(rows) * 10,
            "Adjusted Close": close - 0.05,
        },
        index=index,
    )


def test_features_are_causal_and_target_is_next_session_return() -> None:
    data = market_data(80)
    features = prepare_features(data)
    target = prepare_target(data, features)

    assert features.loc[data.index[20], "SMA 5"] == pytest.approx(
        data["Close"].iloc[16:21].mean()
    )
    assert target.iloc[0] == pytest.approx(
        (data["Close"].iloc[1] - data["Close"].iloc[0]) / data["Close"].iloc[0]
    )
    assert pd.isna(target.iloc[-1])

    changed_future = data.copy()
    changed_future.iloc[-1, changed_future.columns.get_loc("Close")] *= 2
    changed_features = prepare_features(changed_future)
    pd.testing.assert_frame_equal(
        features.iloc[:-1], changed_features.iloc[:-1], check_names=False
    )


def test_invalid_values_are_missing_and_infinity_does_not_escape() -> None:
    data = market_data(70)
    data.iloc[10, data.columns.get_loc("Volume")] = -1
    data.iloc[11, data.columns.get_loc("Close")] = np.inf
    features = prepare_features(data)

    assert features.iloc[10]["Close"] != features.iloc[10]["Close"]
    assert features.iloc[11]["Close"] != features.iloc[11]["Close"]
    assert not np.isinf(features.to_numpy(dtype=float)).any()


def test_training_persists_model_evaluation_and_predicts(tmp_path) -> None:
    data = market_data()
    result = train_model(data, "RELIANCE", output_dir=tmp_path)
    evaluation = result["evaluation"]
    assert evaluation["split"]["strategy"] == "chronological"
    assert evaluation["split"]["train_samples"] > evaluation["split"]["test_samples"]
    assert int(result["model"].estimator.named_steps["scaler"].n_samples_seen_) == (
        evaluation["split"]["train_samples"]
    )
    assert set(evaluation["test"]["model"]) == {"mae", "mse", "rmse", "r2"}
    assert "zero_return_baseline" in evaluation["test"]

    report_path = tmp_path / "RELIANCE_evaluation.json"
    assert json.loads(report_path.read_text(encoding="utf-8"))["symbol"] == "RELIANCE"
    loaded = load_model("RELIANCE", path=tmp_path / "RELIANCE.joblib")
    prediction = predict_stock(data, "RELIANCE", model=loaded)

    assert prediction["status"] == "success"
    assert prediction["predicted_close"] == pytest.approx(
        prediction["current_close"] * (1 + prediction["predicted_return"])
    )
    assert prediction["predicted_direction"] in {"UP", "DOWN", "FLAT"}
    assert get_model_information(loaded)["status"] == "trained"
    assert evaluate_model(
        loaded,
        prepare_features(data).iloc[-5:],
        prepare_target(data, prepare_features(data)).iloc[-5:],
    )["sample_count"] == 4


def test_missing_training_data_and_insufficient_prediction_history_fail(tmp_path) -> None:
    with pytest.raises(ValueError, match="required market-data columns"):
        prepare_features(pd.DataFrame({"Close": [10]}))
    with pytest.raises(ValueError, match="At least"):
        train_model(market_data(20), "RELIANCE", output_dir=tmp_path)

    fitted = train_model(market_data(), "RELIANCE", output_dir=tmp_path)["model"]
    with pytest.raises(ValueError, match="historical rows are required"):
        predict_stock(market_data(20), "RELIANCE", model=fitted)


def test_missing_artifact_is_not_replaced_with_a_fake_prediction(tmp_path) -> None:
    with pytest.raises(FileNotFoundError):
        predict_stock(
            market_data(),
            "UNKNOWN",
            model_path=tmp_path / "UNKNOWN.joblib",
        )
