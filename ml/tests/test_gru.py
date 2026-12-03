"""Focused tests for the independent GRU forecasting package."""

import json

import numpy as np
import pandas as pd
import pytest

torch = pytest.importorskip("torch")

from ml.models.gru import (  # noqa: E402
    GRUConfig,
    evaluate_model,
    load_model,
    predict_stock,
    prepare_features,
    prepare_target,
    save_model,
    train_model,
)
from ml.models.gru.network import build_network  # noqa: E402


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


def small_config() -> GRUConfig:
    return GRUConfig(
        sequence_length=4,
        hidden_size=4,
        num_layers=1,
        epochs=2,
        batch_size=32,
        patience=2,
        seed=7,
    )


def test_gru_sequence_training_scaler_checkpoint_and_prediction(tmp_path) -> None:
    data = market_data()
    config = small_config()
    result = train_model(data, "SYNTH", output_dir=tmp_path, config=config)
    model = result["model"]
    report = result["evaluation"]
    network = build_network(len(model.feature_columns), model.network_config)
    assert isinstance(network.recurrent, torch.nn.GRU)
    assert report["split"]["strategy"] == "chronological"
    assert report["split"]["boundary_purged_samples"] == 2
    assert model.scaler_fit_rows < int(len(data) * 0.70)

    expected_count = len(data) - config.sequence_length
    assert evaluate_model(model, data)["sample_count"] == expected_count

    checkpoint = save_model(model, tmp_path / "saved.pt")
    loaded = load_model("SYNTH", path=checkpoint, device="cpu")
    prediction = predict_stock(data, "SYNTH", model=loaded, device="cpu")
    assert prediction["status"] == "success"
    assert prediction["model_name"] == "GRU"
    assert prediction["predicted_close"] == pytest.approx(
        prediction["current_close"] * (1 + prediction["predicted_return"])
    )
    assert json.loads((tmp_path / "SYNTH_evaluation.json").read_text())["history"]
