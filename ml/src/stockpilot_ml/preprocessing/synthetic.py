"""Synthetic daily data for environment checks only."""

import numpy as np
import pandas as pd

SEED = 42
FEATURES = ["weekday", "day_index"]


def make_daily_data(seed: int = SEED) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2025-01-01", periods=365, freq="D")
    index = np.arange(len(dates))
    weekday = dates.day_of_week.to_numpy()
    demand = 30 + 8 * (weekday >= 5) + 0.02 * index + rng.normal(0, 2, len(dates))
    return pd.DataFrame(
        {
            "date": dates,
            "weekday": weekday,
            "day_index": index,
            "quantity": np.maximum(0, np.rint(demand)).astype(np.int64),
        }
    )


def split_daily(data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    if len(data) < 5 or not data["date"].is_monotonic_increasing:
        raise ValueError("Expected at least five chronologically ordered rows")
    if data["date"].duplicated().any():
        raise ValueError("Duplicate dates")
    boundary = len(data) * 4 // 5
    return data.iloc[:boundary].copy(), data.iloc[boundary:].copy()
