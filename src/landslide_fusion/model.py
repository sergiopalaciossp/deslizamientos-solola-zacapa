"""LSTM-FCN multivariado (Karim et al. 2019) con los hiperparámetros de Wen & Teo (2025), §2.4 y §5.2.2.

  Rama FCN : Conv1d(128, k=8) -> BN -> ReLU -> SE ; Conv1d(256, k=5) -> BN -> ReLU -> SE ;
             Conv1d(128, k=3) -> BN -> ReLU ; promedio global (GAP)
  Rama LSTM: "dimension shuffle" (la secuencia pasa a tener C pasos de T características) -> LSTM(100) -> dropout 0.8
  Salida   : concatenación -> Linear -> (softmax en la pérdida de entropía cruzada)

ESTADO: escrito siguiendo el artículo; NO se pudo ejecutar en el entorno de desarrollo (sin PyTorch).
Correr primero `python scripts/09_train_lstm_fcn.py --smoke` (datos sintéticos) en una máquina con PyTorch.
"""
from __future__ import annotations

import torch
from torch import nn


class SqueezeExcite1d(nn.Module):
    def __init__(self, ch: int, reduction: int = 16):
        super().__init__()
        self.fc = nn.Sequential(nn.Linear(ch, max(ch // reduction, 4)), nn.ReLU(), nn.Linear(max(ch // reduction, 4), ch), nn.Sigmoid())

    def forward(self, x):                       # x: (B, ch, T)
        w = self.fc(x.mean(dim=2))              # squeeze: promedio temporal -> excite
        return x * w.unsqueeze(2)


class LSTMFCN(nn.Module):
    def __init__(self, in_channels: int = 7, seq_len: int = 209, n_classes: int = 2, filters=(128, 256, 128),
                 kernels=(8, 5, 3), lstm_hidden: int = 100, lstm_dropout: float = 0.8, dimension_shuffle: bool = True):
        super().__init__()
        f1, f2, f3 = filters
        k1, k2, k3 = kernels
        self.shuffle = dimension_shuffle
        self.fcn = nn.Sequential(
            nn.Conv1d(in_channels, f1, k1, padding="same"), nn.BatchNorm1d(f1), nn.ReLU(), SqueezeExcite1d(f1),
            nn.Conv1d(f1, f2, k2, padding="same"), nn.BatchNorm1d(f2), nn.ReLU(), SqueezeExcite1d(f2),
            nn.Conv1d(f2, f3, k3, padding="same"), nn.BatchNorm1d(f3), nn.ReLU(),
        )
        lstm_in = seq_len if dimension_shuffle else in_channels
        self.lstm = nn.LSTM(input_size=lstm_in, hidden_size=lstm_hidden, num_layers=1, batch_first=True)
        self.drop = nn.Dropout(lstm_dropout)
        self.head = nn.Linear(f3 + lstm_hidden, n_classes)

    def forward(self, x):                       # x: (B, C, T)
        a = self.fcn(x).mean(dim=2)             # GAP -> (B, f3)
        seq = x if self.shuffle else x.transpose(1, 2)   # shuffle: (B, C, T) = C pasos x T features
        out, _ = self.lstm(seq)
        b = self.drop(out[:, -1, :])
        return self.head(torch.cat([a, b], dim=1))
