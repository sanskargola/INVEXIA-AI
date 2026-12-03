"""Causal PyTorch Transformer encoder with sinusoidal positional encoding."""

import math
from typing import Any


def build_network(feature_count: int, config: dict[str, Any]) -> Any:
    try:
        import torch
        from torch import nn
    except ImportError as exc:
        raise ImportError(
            "PyTorch is required for Transformer training and inference. "
            "Install a CPU or CUDA build of torch."
        ) from exc

    d_model = int(config["d_model"])
    nhead = int(config["nhead"])
    num_layers = int(config["num_layers"])
    feedforward = int(config["dim_feedforward"])
    dropout = float(config["dropout"])
    if d_model < 1 or nhead < 1 or d_model % nhead:
        raise ValueError("d_model must be positive and divisible by nhead.")
    if num_layers < 1 or feedforward < 1:
        raise ValueError("num_layers and dim_feedforward must be positive.")
    if not 0 <= dropout < 1:
        raise ValueError("dropout must be in the range [0, 1).")

    class PositionalEncoding(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            positions = torch.arange(
                int(config["sequence_length"]), dtype=torch.float32
            ).unsqueeze(1)
            frequencies = torch.exp(
                torch.arange(0, d_model, 2, dtype=torch.float32)
                * (-math.log(10000.0) / d_model)
            )
            encoding = torch.zeros(
                int(config["sequence_length"]), d_model, dtype=torch.float32
            )
            encoding[:, 0::2] = torch.sin(positions * frequencies)
            encoding[:, 1::2] = torch.cos(
                positions * frequencies[: encoding[:, 1::2].shape[1]]
            )
            self.register_buffer("encoding", encoding.unsqueeze(0))

        def forward(self, inputs: Any) -> Any:
            return inputs + self.encoding[:, : inputs.shape[1], :]

    class TransformerRegressor(nn.Module):
        def __init__(self) -> None:
            super().__init__()
            self.input_projection = nn.Linear(feature_count, d_model)
            self.position = PositionalEncoding()
            layer = nn.TransformerEncoderLayer(
                d_model=d_model,
                nhead=nhead,
                dim_feedforward=feedforward,
                dropout=dropout,
                activation="gelu",
                batch_first=True,
                norm_first=True,
            )
            self.encoder = nn.TransformerEncoder(layer, num_layers=num_layers)
            self.output = nn.Linear(d_model, 1)

        def forward(self, inputs: Any) -> Any:
            projected = self.position(self.input_projection(inputs))
            length = projected.shape[1]
            causal_mask = torch.triu(
                torch.ones(length, length, dtype=torch.bool, device=inputs.device),
                diagonal=1,
            )
            encoded = self.encoder(projected, mask=causal_mask)
            return self.output(encoded[:, -1, :]).squeeze(-1)

    return TransformerRegressor()
