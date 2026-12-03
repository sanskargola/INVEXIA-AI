"""Shared causal data preparation and training workflow for sequence forecasters."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

REQUIRED_COLUMNS = ("Open", "High", "Low", "Close", "Volume")
FEATURE_COLUMNS = (
    "Open",
    "High",
    "Low",
    "Close",
    "Volume",
    "Daily Return",
    "Previous Day Return",
    "5-Day Return",
    "10-Day Return",
    "20-Day Return",
    "Price Momentum",
    "High-Low Range",
    "SMA 5",
    "SMA 10",
    "SMA 20",
    "SMA 50",
    "EMA 10",
    "EMA 20",
    "EMA 50",
    "RSI 14",
    "MACD",
    "MACD Signal",
    "MACD Histogram",
    "Bollinger Upper Band",
    "Bollinger Lower Band",
    "ATR 14",
    "Rolling Volatility",
    "5-Day Volatility",
    "10-Day Volatility",
    "20-Day Volatility",
    "Volume Change",
    "Average Volume",
    "Relative Volume",
)


@dataclass
class SequenceForecastBundle:
    """A trained sequence model and its training-only preprocessing state."""

    architecture: str
    symbol: str
    feature_columns: tuple[str, ...]
    sequence_length: int
    scaler_mean: np.ndarray
    scaler_scale: np.ndarray
    scaler_fit_rows: int
    network_state: dict[str, Any]
    network_config: dict[str, Any]
    history: list[dict[str, float]]
    best_epoch: int
    model_version: str = "1.0"


def _torch() -> Any:
    try:
        import torch
    except ImportError as exc:
        raise ImportError(
            "PyTorch is required for sequence-model training and inference. "
            "Install a CPU or CUDA build of torch."
        ) from exc
    return torch


def _normalize_column(column: object) -> str:
    normalized = re.sub(r"[\s_-]+", "", str(column)).lower()
    names = {
        "open": "Open",
        "high": "High",
        "low": "Low",
        "close": "Close",
        "volume": "Volume",
        "date": "Date",
        "datetime": "Date",
    }
    return names.get(normalized, str(column))


def clean_market_data(data: pd.DataFrame) -> pd.DataFrame:
    """Validate OHLCV input and return sorted, numeric market observations."""
    if not isinstance(data, pd.DataFrame):
        raise TypeError("Historical market data must be a pandas DataFrame.")
    if data.empty:
        raise ValueError("Historical market data is empty.")

    frame = data.copy()
    frame.columns = [_normalize_column(column) for column in frame.columns]
    if len(set(frame.columns)) != len(frame.columns):
        raise ValueError("Input contains duplicate columns after name normalization.")
    if "Date" in frame.columns:
        frame.index = pd.to_datetime(frame.pop("Date"), errors="coerce")
        frame = frame.loc[frame.index.notna()].sort_index()
    elif isinstance(frame.index, pd.DatetimeIndex):
        frame = frame.loc[~frame.index.isna()].sort_index()

    missing = [column for column in REQUIRED_COLUMNS if column not in frame.columns]
    if missing:
        raise ValueError("Missing required market-data columns: " + ", ".join(missing))
    frame = frame.loc[:, list(REQUIRED_COLUMNS)]
    for column in REQUIRED_COLUMNS:
        frame[column] = pd.to_numeric(frame[column], errors="coerce").replace(
            [np.inf, -np.inf], np.nan
        )

    price_columns = ["Open", "High", "Low", "Close"]
    valid = (
        frame[price_columns].gt(0).all(axis=1)
        & frame["Volume"].ge(0)
        & frame["High"].ge(frame["Low"])
        & frame["High"].ge(frame["Open"])
        & frame["High"].ge(frame["Close"])
        & frame["Low"].le(frame["Open"])
        & frame["Low"].le(frame["Close"])
    )
    frame.loc[~valid, list(REQUIRED_COLUMNS)] = np.nan
    if isinstance(frame.index, pd.DatetimeIndex):
        frame = frame.loc[~frame.index.duplicated(keep="last")]
    if frame.empty:
        raise ValueError("No rows have a usable date or market-data index.")
    return frame


def prepare_features(data: pd.DataFrame) -> pd.DataFrame:
    """Build indicators using only data available at the end of each session."""
    from ._market_features import prepare_market_features

    return prepare_market_features(data).loc[:, list(FEATURE_COLUMNS)]


def prepare_target(
    data: pd.DataFrame, features: Optional[pd.DataFrame] = None
) -> pd.Series:
    """Return each observation's next-session percentage change in close."""
    market = clean_market_data(data)
    target = market["Close"].shift(-1).div(market["Close"]).sub(1)
    target = target.replace([np.inf, -np.inf], np.nan)
    target.name = "Next Day Return"
    return target.reindex(features.index) if features is not None else target


def _safe_symbol(symbol: str) -> str:
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", symbol.strip().upper())
    if not safe or safe in {".", ".."}:
        raise ValueError("A valid stock symbol is required.")
    return safe


def _default_directory(architecture: str) -> Path:
    return Path(__file__).resolve().parents[1] / "saved_models" / architecture


def _artifact_path(
    symbol: str, architecture: str, directory: Optional[str | Path] = None
) -> Path:
    root = Path(directory) if directory is not None else _default_directory(architecture)
    return root / f"{_safe_symbol(symbol)}.pt"


def save_model(
    model: SequenceForecastBundle, path: Optional[str | Path] = None
) -> Path:
    """Save a trained model checkpoint including scaler and training history."""
    if not isinstance(model, SequenceForecastBundle):
        raise TypeError("model must be a SequenceForecastBundle.")
    torch = _torch()
    destination = (
        Path(path)
        if path is not None
        else _artifact_path(model.symbol, model.architecture)
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "architecture": model.architecture,
        "symbol": model.symbol,
        "feature_columns": list(model.feature_columns),
        "sequence_length": model.sequence_length,
        "scaler_mean": model.scaler_mean.tolist(),
        "scaler_scale": model.scaler_scale.tolist(),
        "scaler_fit_rows": model.scaler_fit_rows,
        "network_state": model.network_state,
        "network_config": model.network_config,
        "history": model.history,
        "best_epoch": model.best_epoch,
        "model_version": model.model_version,
    }
    torch.save(payload, destination)
    return destination


def _build_network(
    architecture: str, feature_count: int, config: dict[str, Any]
) -> Any:
    if architecture == "lstm":
        from .lstm.network import build_network
    elif architecture == "gru":
        from .gru.network import build_network
    elif architecture == "transformer":
        from .transformer.network import build_network
    else:
        raise ValueError(f"Unsupported sequence architecture: {architecture!r}.")
    return build_network(feature_count, config)


def _make_sequences(
    features: pd.DataFrame,
    target: pd.Series,
    sequence_length: int,
    scaler_mean: np.ndarray,
    scaler_scale: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    values = features.to_numpy(dtype=np.float64)
    values = np.where(np.isfinite(values), values, scaler_mean)
    values = ((values - scaler_mean) / scaler_scale).astype(np.float32)
    labels = target.to_numpy(dtype=np.float32)
    sequences = np.stack(
        [
            values[index - sequence_length + 1 : index + 1]
            for index in range(sequence_length - 1, len(values) - 1)
        ]
    )
    return sequences, labels[sequence_length - 1 : len(values) - 1]


def _metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    errors = predicted - actual
    mse = float(np.mean(errors**2))
    return {
        "mae": float(np.mean(np.abs(errors))),
        "mse": mse,
        "rmse": float(np.sqrt(mse)),
        "r2": (
            float(1 - np.sum(errors**2) / np.sum((actual - np.mean(actual)) ** 2))
            if len(actual) > 1 and np.sum((actual - np.mean(actual)) ** 2) > 0
            else 0.0
        ),
    }


def _predict_array(
    model: SequenceForecastBundle, sequences: np.ndarray, device: str
) -> np.ndarray:
    torch = _torch()
    network = _build_network(
        model.architecture, len(model.feature_columns), model.network_config
    )
    network.load_state_dict(model.network_state)
    selected_device = _select_device(torch, device)
    network.to(selected_device)
    network.eval()
    with torch.no_grad():
        output = network(torch.as_tensor(sequences, device=selected_device))
    return output.detach().cpu().numpy().reshape(-1).astype(float)


def _select_device(torch: Any, requested: str) -> Any:
    if requested == "auto":
        return torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if requested.startswith("cuda") and not torch.cuda.is_available():
        raise ValueError("CUDA was requested but is not available.")
    return torch.device(requested)


def _evaluation_for_indices(
    model: SequenceForecastBundle,
    sequences: np.ndarray,
    labels: np.ndarray,
    anchors: np.ndarray,
    device: str,
) -> dict[str, Any]:
    offsets = anchors - (model.sequence_length - 1)
    if len(offsets) < 1:
        raise ValueError("At least one valid sequence is required for evaluation.")
    actual = labels[offsets]
    predicted = _predict_array(model, sequences[offsets], device)
    return {
        "sample_count": int(len(actual)),
        "model": _metrics(actual, predicted),
        "zero_return_baseline": _metrics(actual, np.zeros_like(actual)),
    }


def evaluate_model(
    model: SequenceForecastBundle,
    data: pd.DataFrame,
    device: str = "auto",
) -> dict[str, Any]:
    """Evaluate on the available labeled observations after the first input window."""
    if not isinstance(model, SequenceForecastBundle):
        raise TypeError("model must be a SequenceForecastBundle.")
    features = prepare_features(data).reindex(columns=model.feature_columns)
    target = prepare_target(data, features)
    if len(features) < model.sequence_length + 1:
        raise ValueError("Not enough historical rows to evaluate this sequence model.")
    sequences, labels = _make_sequences(
        features,
        target,
        model.sequence_length,
        model.scaler_mean,
        model.scaler_scale,
    )
    anchors = np.arange(model.sequence_length - 1, len(features) - 1)
    return _evaluation_for_indices(
        model, sequences, labels, anchors, device
    )


def train_forecaster(
    data: pd.DataFrame,
    symbol: str,
    architecture: str,
    config: Any,
    output_dir: Optional[str | Path] = None,
) -> dict[str, Any]:
    """Train with chronological, purged splits and validation early stopping."""
    if not symbol or not symbol.strip():
        raise ValueError("A stock symbol is required for training.")
    torch = _torch()
    settings = asdict(config)
    sequence_length = int(settings["sequence_length"])
    if sequence_length < 1:
        raise ValueError("sequence_length must be at least one.")
    if settings["epochs"] < 1 or settings["patience"] < 1:
        raise ValueError("epochs and patience must be positive.")
    if settings["batch_size"] < 1:
        raise ValueError("batch_size must be positive.")

    features = prepare_features(data)
    target = prepare_target(data, features)
    valid = target.notna().to_numpy() & np.isfinite(target.to_numpy(dtype=float))
    sample_count = int(valid.sum())
    if sample_count < sequence_length + 6:
        raise ValueError(
            f"At least {sequence_length + 6} labeled observations are required "
            f"for sequence length {sequence_length}; received {sample_count}."
        )

    valid_positions = np.flatnonzero(valid)
    train_end = int(sample_count * 0.70)
    validation_end = int(sample_count * 0.85)
    train_anchors = valid_positions[sequence_length - 1 : train_end - 1]
    validation_anchors = valid_positions[train_end : validation_end - 1]
    test_anchors = valid_positions[validation_end:]
    if min(len(train_anchors), len(validation_anchors), len(test_anchors)) < 1:
        raise ValueError(
            "Not enough samples for non-empty 70/15/15 chronological splits "
            "after purging next-day labels at split boundaries."
        )

    scaler_fit_rows = int(train_anchors[-1] + 1)
    raw_training_observations = features.iloc[:scaler_fit_rows].to_numpy(
        dtype=np.float64
    )
    finite_training_observations = np.where(
        np.isfinite(raw_training_observations), raw_training_observations, np.nan
    )
    scaler_mean = np.nanmean(finite_training_observations, axis=0)
    scaler_mean = np.where(np.isfinite(scaler_mean), scaler_mean, 0.0)
    scaler_scale = np.nanstd(finite_training_observations, axis=0)
    scaler_scale = np.where(
        np.isfinite(scaler_scale) & (scaler_scale > 0), scaler_scale, 1.0
    )

    sequences, labels = _make_sequences(
        features, target, sequence_length, scaler_mean, scaler_scale
    )
    offsets = sequence_length - 1
    train_offsets = train_anchors - offsets
    validation_offsets = validation_anchors - offsets
    test_offsets = test_anchors - offsets

    seed = int(settings["seed"])
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    try:
        torch.use_deterministic_algorithms(True, warn_only=True)
    except TypeError:
        torch.use_deterministic_algorithms(True)
    selected_device = _select_device(torch, settings.get("device", "auto"))
    network_config = {
        key: value
        for key, value in settings.items()
        if key not in {
            "epochs",
            "batch_size",
            "learning_rate",
            "patience",
            "min_delta",
            "seed",
            "device",
        }
    }
    network = _build_network(architecture, len(features.columns), network_config)
    network.to(selected_device)
    optimizer = torch.optim.Adam(
        network.parameters(),
        lr=float(settings["learning_rate"]),
        weight_decay=float(settings.get("weight_decay", 0.0)),
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="min", patience=max(1, int(settings["patience"]) // 3)
    )
    loss_function = torch.nn.MSELoss()
    x_train = torch.as_tensor(sequences[train_offsets], device=selected_device)
    y_train = torch.as_tensor(labels[train_offsets], device=selected_device)
    x_validation = torch.as_tensor(
        sequences[validation_offsets], device=selected_device
    )
    y_validation = torch.as_tensor(
        labels[validation_offsets], device=selected_device
    )

    history: list[dict[str, float]] = []
    best_loss = float("inf")
    best_state: Optional[dict[str, Any]] = None
    best_epoch = 0
    epochs_without_improvement = 0
    batch_size = int(settings["batch_size"])
    for epoch in range(1, int(settings["epochs"]) + 1):
        network.train()
        total_loss = 0.0
        for start in range(0, len(x_train), batch_size):
            batch_x = x_train[start : start + batch_size]
            batch_y = y_train[start : start + batch_size]
            optimizer.zero_grad(set_to_none=True)
            loss = loss_function(network(batch_x), batch_y)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.detach()) * len(batch_x)

        network.eval()
        with torch.no_grad():
            validation_loss = float(loss_function(network(x_validation), y_validation))
        scheduler.step(validation_loss)
        training_loss = total_loss / len(x_train)
        history.append(
            {
                "epoch": float(epoch),
                "training_loss": float(training_loss),
                "validation_loss": validation_loss,
            }
        )
        if validation_loss < best_loss - float(settings["min_delta"]):
            best_loss = validation_loss
            best_epoch = epoch
            best_state = {
                name: tensor.detach().cpu().clone()
                for name, tensor in network.state_dict().items()
            }
            epochs_without_improvement = 0
        else:
            epochs_without_improvement += 1
            if epochs_without_improvement >= int(settings["patience"]):
                break

    if best_state is None:
        raise RuntimeError("Training did not produce a valid validation checkpoint.")
    bundle = SequenceForecastBundle(
        architecture=architecture,
        symbol=symbol.strip().upper(),
        feature_columns=tuple(features.columns),
        sequence_length=sequence_length,
        scaler_mean=scaler_mean,
        scaler_scale=scaler_scale,
        scaler_fit_rows=scaler_fit_rows,
        network_state=best_state,
        network_config=network_config,
        history=history,
        best_epoch=best_epoch,
    )
    destination = Path(output_dir) if output_dir is not None else _default_directory(architecture)
    destination.mkdir(parents=True, exist_ok=True)
    checkpoint_path = save_model(
        bundle, _artifact_path(symbol, architecture, destination)
    )
    validation_metrics = _evaluation_for_indices(
        bundle, sequences, labels, validation_anchors, str(selected_device)
    )
    test_metrics = _evaluation_for_indices(
        bundle, sequences, labels, test_anchors, str(selected_device)
    )
    report = {
        "symbol": bundle.symbol,
        "model_name": architecture.upper(),
        "model_version": bundle.model_version,
        "split": {
            "strategy": "chronological",
            "train_fraction": 0.70,
            "validation_fraction": 0.15,
            "test_fraction": 0.15,
            "train_samples": int(len(train_anchors)),
            "validation_samples": int(len(validation_anchors)),
            "test_samples": int(len(test_anchors)),
            "boundary_purged_samples": 2,
            "sequence_length": sequence_length,
            "scaler_fit_rows": bundle.scaler_fit_rows,
        },
        "best_epoch": best_epoch,
        "history": history,
        "validation": validation_metrics,
        "test": test_metrics,
        "artifact_path": str(checkpoint_path),
        "evaluation_timestamp": datetime.now(timezone.utc).isoformat(),
    }
    history_plot = destination / f"{_safe_symbol(symbol)}_training_history.png"
    plot_history(bundle, path=history_plot)
    report["training_history_plot"] = str(history_plot)
    predictions_plot = destination / f"{_safe_symbol(symbol)}_test_predictions.png"
    plot_predictions(
        bundle, features, target, sequences, labels, test_anchors,
        device=str(selected_device), path=predictions_plot,
    )
    report["test_predictions_plot"] = str(predictions_plot)
    report_path = destination / f"{_safe_symbol(symbol)}_evaluation.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    logger.info("Saved %s checkpoint and evaluation report for %s", architecture, symbol)
    return {"model": bundle, "evaluation": report}


def load_model(
    symbol: str,
    architecture: str,
    path: Optional[str | Path] = None,
    device: str = "auto",
) -> SequenceForecastBundle:
    """Load a saved checkpoint and rebuild its architecture on the selected device."""
    torch = _torch()
    artifact = Path(path) if path is not None else _artifact_path(symbol, architecture)
    if not artifact.is_file():
        raise FileNotFoundError(f"No trained model artifact found at {artifact}.")
    selected_device = _select_device(torch, device)
    payload = torch.load(artifact, map_location=selected_device, weights_only=False)
    if payload.get("architecture") != architecture:
        raise ValueError(
            f"Artifact architecture {payload.get('architecture')!r} "
            f"does not match {architecture!r}."
        )
    if symbol and payload.get("symbol", "").upper() != symbol.upper():
        raise ValueError(
            f"Artifact symbol {payload.get('symbol')!r} does not match {symbol!r}."
        )
    bundle = SequenceForecastBundle(
        architecture=payload["architecture"],
        symbol=payload["symbol"],
        feature_columns=tuple(payload["feature_columns"]),
        sequence_length=int(payload["sequence_length"]),
        scaler_mean=np.asarray(payload["scaler_mean"], dtype=np.float64),
        scaler_scale=np.asarray(payload["scaler_scale"], dtype=np.float64),
        scaler_fit_rows=int(payload["scaler_fit_rows"]),
        network_state=payload["network_state"],
        network_config=payload["network_config"],
        history=payload["history"],
        best_epoch=int(payload["best_epoch"]),
        model_version=payload.get("model_version", "1.0"),
    )
    network = _build_network(
        architecture, len(bundle.feature_columns), bundle.network_config
    )
    network.load_state_dict(bundle.network_state)
    network.to(selected_device)
    return bundle


def predict_stock(
    data: pd.DataFrame,
    symbol: str,
    architecture: str,
    model: Optional[SequenceForecastBundle] = None,
    model_path: Optional[str | Path] = None,
    device: str = "auto",
) -> dict[str, Any]:
    """Predict next-session close/direction using the latest causal input window."""
    if model is None:
        model = load_model(symbol, architecture, path=model_path, device=device)
    if model.architecture != architecture:
        raise ValueError("The supplied model uses a different architecture.")
    if model.symbol.upper() != symbol.upper():
        raise ValueError(
            f"Model for {model.symbol!r} cannot predict symbol {symbol!r}."
        )
    market = clean_market_data(data)
    if len(market) < model.sequence_length:
        raise ValueError(
            f"At least {model.sequence_length} historical rows are required; "
            f"received {len(market)}."
        )
    current_close = market["Close"].iloc[-1]
    if not np.isfinite(current_close) or current_close <= 0:
        raise ValueError("The latest row does not contain a valid closing price.")
    features = prepare_features(data).reindex(columns=model.feature_columns)
    raw = features.iloc[-model.sequence_length :].to_numpy(dtype=np.float64)
    raw = np.where(np.isfinite(raw), raw, model.scaler_mean)
    sequence = ((raw - model.scaler_mean) / model.scaler_scale).astype(np.float32)
    predicted_return = float(
        _predict_array(model, sequence[None, ...], device)[0]
    )
    if not np.isfinite(predicted_return):
        raise ValueError("The trained model returned a non-finite prediction.")
    predicted_close = float(current_close * (1 + predicted_return))
    direction = (
        "UP" if predicted_return > 0 else "DOWN" if predicted_return < 0 else "FLAT"
    )
    arch_labels = {
        "lstm": "LSTM",
        "gru": "GRU",
        "transformer": "Transformer",
    }
    return {
        "symbol": symbol.upper(),
        "model_name": arch_labels.get(architecture, architecture.upper()),
        "sequence_length": model.sequence_length,
        "prediction_horizon": "1 trading day",
        "current_close": float(current_close),
        "predicted_return": predicted_return,
        "predicted_close": predicted_close,
        "predicted_direction": direction,
        "model_version": model.model_version,
        "prediction_timestamp": datetime.now(timezone.utc).isoformat(),
        "status": "success",
    }


def get_model_information(
    architecture: str,
    model: Optional[SequenceForecastBundle] = None,
    symbol: Optional[str] = None,
) -> dict[str, Any]:
    """Return JSON-compatible model metadata without fabricating a trained state."""
    if model is not None:
        if model.architecture != architecture:
            raise ValueError("The supplied model uses a different architecture.")
        return {
            "symbol": model.symbol,
            "model_name": architecture.upper(),
            "model_version": model.model_version,
            "prediction_horizon": "1 trading day",
            "feature_count": len(model.feature_columns),
            "features": list(model.feature_columns),
            "sequence_length": model.sequence_length,
            "best_epoch": model.best_epoch,
            "status": "trained",
        }
    if not symbol:
        raise ValueError("Provide a model or symbol to get model information.")
    artifact = _artifact_path(symbol, architecture)
    return {
        "symbol": symbol.upper(),
        "model_name": architecture.upper(),
        "model_version": "1.0",
        "prediction_horizon": "1 trading day",
        "artifact_path": str(artifact),
        "status": "available" if artifact.is_file() else "not_trained",
    }


def plot_history(
    model_or_history: SequenceForecastBundle | list[dict[str, float]],
    path: Optional[str | Path] = None,
) -> Any:
    """Plot training and validation losses; import matplotlib only when requested."""
    try:
        import matplotlib
        matplotlib.use("Agg", force=True)
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise ImportError(
            "Matplotlib is required to plot model history. Install matplotlib."
        ) from exc
    history = (
        model_or_history.history
        if isinstance(model_or_history, SequenceForecastBundle)
        else model_or_history
    )
    if not history:
        raise ValueError("Training history is empty.")
    epochs = [item["epoch"] for item in history]
    figure, axis = plt.subplots()
    axis.plot(epochs, [item["training_loss"] for item in history], label="Training")
    axis.plot(
        epochs, [item["validation_loss"] for item in history], label="Validation"
    )
    axis.set(xlabel="Epoch", ylabel="Mean squared error", title="Training history")
    axis.legend()
    figure.tight_layout()
    if path is not None:
        figure.savefig(path)
    return figure


def plot_predictions(
    model: SequenceForecastBundle,
    features: pd.DataFrame,
    target: pd.Series,
    sequences: np.ndarray,
    labels: np.ndarray,
    anchors: np.ndarray,
    device: str = "auto",
    path: Optional[str | Path] = None,
) -> Any:
    """Plot held-out actual/predicted returns and corresponding close prices."""
    try:
        import matplotlib
        matplotlib.use("Agg", force=True)
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise ImportError(
            "Matplotlib is required to plot predictions. Install matplotlib."
        ) from exc
    if not len(anchors):
        raise ValueError("No held-out prediction anchors are available.")
    offsets = anchors - (model.sequence_length - 1)
    actual_returns = labels[offsets]
    predicted_returns = _predict_array(model, sequences[offsets], device)
    close = features["Close"].to_numpy(dtype=float)
    actual_close = close[anchors] * (1 + actual_returns)
    predicted_close = close[anchors] * (1 + predicted_returns)

    figure, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    axes[0].plot(anchors, actual_returns, label="Actual return")
    axes[0].plot(anchors, predicted_returns, label="Predicted return")
    axes[0].set_ylabel("Next-session return")
    axes[1].plot(anchors, actual_close, label="Actual close")
    axes[1].plot(anchors, predicted_close, label="Predicted close")
    axes[1].set_ylabel("Close price")
    axes[1].set_xlabel("Chronological observation")
    for axis in axes:
        axis.legend()
    figure.tight_layout()
    if path is not None:
        figure.savefig(path)
    return figure
