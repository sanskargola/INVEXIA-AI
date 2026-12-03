"""Configuration for the LSTM forecaster."""

from dataclasses import dataclass


@dataclass
class LSTMConfig:
    sequence_length: int = 30
    hidden_size: int = 32
    num_layers: int = 1
    dropout: float = 0.0
    epochs: int = 100
    batch_size: int = 32
    learning_rate: float = 1e-3
    patience: int = 12
    min_delta: float = 1e-6
    weight_decay: float = 0.0
    seed: int = 42
    device: str = "auto"
