"""Configuration for the Transformer encoder forecaster."""

from dataclasses import dataclass


@dataclass
class TransformerConfig:
    sequence_length: int = 60
    d_model: int = 32
    nhead: int = 4
    num_layers: int = 2
    dim_feedforward: int = 64
    dropout: float = 0.0
    epochs: int = 100
    batch_size: int = 32
    learning_rate: float = 1e-3
    patience: int = 12
    min_delta: float = 1e-6
    weight_decay: float = 0.0
    seed: int = 42
    device: str = "auto"
