"""Validation metrics (T.6, H.9–H.10)."""

from __future__ import annotations

import numpy as np


def mape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mask = np.abs(y_true) > 1e-9
    if not np.any(mask):
        return 0.0
    return float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100.0)


def coverage(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Fraction of predictions that do not overpredict (ŷ ≤ y). H.9."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    return float(np.mean(y_pred <= y_true) * 100.0)


def asymmetric_loss(y_true: np.ndarray, y_pred: np.ndarray, w: float = 10.0) -> float:
    """H.10: overprediction weighted by w."""
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    err = y_pred - y_true
    loss = np.where(err > 0, w * err, -err)
    return float(np.mean(loss))