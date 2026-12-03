import pandas as pd
import pytest

from stockpilot_ml.preprocessing.synthetic import make_daily_data, split_daily


def test_data_and_split() -> None:
    data = make_daily_data()
    pd.testing.assert_frame_equal(data, make_daily_data())
    assert (data["quantity"] >= 0).all()
    train, test = split_daily(data)
    assert (len(train), len(test)) == (292, 73)
    assert train["date"].max() < test["date"].min()


def test_invalid_split() -> None:
    data = make_daily_data()
    with pytest.raises(ValueError):
        split_daily(data.iloc[:2])
    with pytest.raises(ValueError):
        split_daily(data.iloc[::-1])

    duplicate = data.copy()
    duplicate["date"] = data["date"].shift(1).fillna(data["date"])

    assert duplicate["date"].is_monotonic_increasing
    assert duplicate["date"].duplicated().any()

    with pytest.raises(ValueError, match="Duplicate dates"):
        split_daily(duplicate)
