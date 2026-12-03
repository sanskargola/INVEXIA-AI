"""Sinusoidal Transformer positional encoding."""

import math

import torch
from torch import nn


def positional_encoding(sequence_length: int, d_model: int) -> torch.Tensor:
    if sequence_length < 1 or d_model < 1:
        raise ValueError("sequence_length and d_model must be positive.")
    positions = torch.arange(sequence_length, dtype=torch.float32).unsqueeze(1)
    frequencies = torch.exp(
        torch.arange(0, d_model, 2, dtype=torch.float32) * (-math.log(10000.0) / d_model)
    )
    encoding = torch.zeros(sequence_length, d_model, dtype=torch.float32)
    encoding[:, 0::2] = torch.sin(positions * frequencies)
    encoding[:, 1::2] = torch.cos(
        positions * frequencies[: encoding[:, 1::2].shape[1]]
    )
    return encoding.unsqueeze(0)


class PositionalEncoding(nn.Module):
    def __init__(self, sequence_length: int, d_model: int):
        super().__init__()
        self.register_buffer("encoding", positional_encoding(sequence_length, d_model))

    def forward(self, inputs: torch.Tensor) -> torch.Tensor:
        if inputs.shape[1] > self.encoding.shape[1]:
            raise ValueError("Input sequence exceeds configured positional encoding length.")
        return inputs + self.encoding[:, : inputs.shape[1], :]
