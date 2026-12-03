"""Focused tests for the independent LSTM forecasting package."""

import json

import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")

from ml.models.lstm import (  # noqa: E402
    LSTMConfig,
    evaluate_model,
    load_model,
    predict_stock,
    prepare_features,
    prepare_target,
    save_model,
    train_model,
)
from ml.models.lstm.network import build_network  # noqa: E402


def market_data(rows: int = 96) -> pd.DataFrame:
    index = pd.bdate_range("2024-01-01", periods=rows)
    close = 80 + np.arange(rows) * 0.15 + np.sin(np.arange(rows) / 3)
    return pd.DataFrame(
        {
            "Open": close - 0.1,
            "High": close + 0.8,
            "Low": close - 0.8,
            "Close": close,
            "Volume": 50_000 + np.arange(rows) * 20,
        },
        index=index,
    )


def small_config() -> LSTMConfig:
    return LSTMConfig(
        sequence_length=4,
        hidden_size=4,
        num_layers=1,
        epochs=2,
        batch_size=32,
        patience=2,
        seed=7,
    )


def test_features_are_causal_and_target_is_next_session_return() -> None:
    data = market_data()
    features = prepare_features(data)
    target = prepare_target(data, features)
    assert target.iloc[0] == pytest.approx(
        data["Close"].iloc[1] / data["Close"].iloc[0] - 1
    )
    assert pd.isna(target.iloc[-1])

    changed_future = data.copy()
    changed_future.iloc[-1, changed_future.columns.get_loc("Close")] *= 2
    pd.testing.assert_frame_equal(
        features.iloc[:-1], prepare_features(changed_future).iloc[:-1]
    )


def test_lstm_sequence_training_scaler_checkpoint_and_prediction(tmp_path) -> None:
    data = market_data()
    config = small_config()
    result = train_model(data, "SYNTH", output_dir=tmp_path, config=config)
    model = result["model"]
    report = result["evaluation"]
    network = build_network(len(model.feature_columns), model.network_config)
    assert isinstance(network.recurrent, torch.nn.LSTM)
    assert report["split"]["strategy"] == "chronological"
    assert report["split"]["boundary_purged_samples"] == 2
    assert report["split"]["scaler_fit_rows"] == model.scaler_fit_rows
    assert model.scaler_fit_rows < int(len(data) * 0.70)

    features = prepare_features(data)
    expected_mean = np.nanmean(
        features.iloc[: model.scaler_fit_rows].to_numpy(dtype=float), axis=0
    )
    np.testing.assert_allclose(model.scaler_mean, expected_mean, rtol=1e-6)
    expected_count = len(data) - config.sequence_length
    assert evaluate_model(model, data)["sample_count"] == expected_count

    checkpoint = save_model(model, tmp_path / "saved.pt")
    loaded = load_model("SYNTH", path=checkpoint, device="cpu")
    prediction = predict_stock(data, "SYNTH", model=loaded, device="cpu")
    assert prediction["status"] == "success"
    assert prediction["predicted_close"] == pytest.approx(
        prediction["current_close"] * (1 + prediction["predicted_return"])
    )
    assert prediction["predicted_direction"] in {"UP", "DOWN", "FLAT"}
    assert json.loads((tmp_path / "SYNTH_evaluation.json").read_text())["history"]


def test_lstm_rejects_missing_model_and_insufficient_data(tmp_path) -> None:
    with pytest.raises(FileNotFoundError, match="No trained model artifact"):
        predict_stock(
            market_data(), "UNKNOWN", model_path=tmp_path / "missing.pt"
        )
    with pytest.raises(ValueError, match="At least"):
        train_model(
            market_data(8),
            "SHORT",
            output_dir=tmp_path,
            config=small_config(),
        )
