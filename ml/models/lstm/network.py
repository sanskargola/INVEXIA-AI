"""PyTorch LSTM regression network."""

from typing import Any


def build_network(feature_count: int, config: dict[str, Any]) -> Any:
    try:
        import torch
        from torch import nn
    except ImportError as exc:
        raise ImportError(
            "PyTorch is required for LSTM training and inference. "
            "Install a CPU or CUDA build of torch."
        ) from exc

    hidden_size = int(config["hidden_size"])
    num_layers = int(config["num_layers"])
    dropout = float(config["dropout"])
    if hidden_size < 1 or num_layers < 1:
        raise ValueError("hidden_size and num_layers must be positive.")
    if not 0 <= dropout < 1:
        raise ValueError("dropout must be in the range [0, 1).")

    class LSTMRegressor(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.recurrent = nn.LSTM(
                input_size=feature_count,
                hidden_size=hidden_size,
                num_layers=num_layers,
                batch_first=True,
                dropout=dropout if num_layers > 1 else 0.0,
            )
            self.output = nn.Linear(hidden_size, 1)

        def forward(self, inputs: Any) -> Any:
            encoded, _ = self.recurrent(inputs)
            return self.output(encoded[:, -1, :]).squeeze(-1)

    return LSTMRegressor()
