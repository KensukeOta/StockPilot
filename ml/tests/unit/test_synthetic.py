import numpy as np
import pandas as pd
import pytest

from stockpilot_ml.preprocessing.synthetic import FEATURES, make_daily_data, split_daily

pytestmark = pytest.mark.unit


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


def test_data_structure() -> None:
    data = make_daily_data()
    assert list(data.columns) == ["date", "weekday", "day_index", "quantity"]
    assert len(data) == 365
    assert data["date"].is_unique
    assert data["date"].is_monotonic_increasing
    assert not data.isna().any().any()
    assert (data["date"].diff().dropna() == pd.Timedelta(days=1)).all()
    np.testing.assert_array_equal(data["day_index"].to_numpy(), np.arange(365))
    np.testing.assert_array_equal(
        data["weekday"].to_numpy(), data["date"].dt.day_of_week.to_numpy()
    )
    assert pd.api.types.is_integer_dtype(data["quantity"].dtype)
    assert FEATURES == ["weekday", "day_index"]


def test_different_seed() -> None:
    first = make_daily_data(42)
    second = make_daily_data(43)
    pd.testing.assert_frame_equal(first[FEATURES], second[FEATURES])
    assert not first["quantity"].equals(second["quantity"])
    pd.testing.assert_frame_equal(second, make_daily_data(43))


@pytest.mark.parametrize("size", [5, 6, 10, 364, 365])
def test_split_boundary(size: int) -> None:
    data = make_daily_data().iloc[:size]
    train, test = split_daily(data)
    assert len(train) == size * 4 // 5
    assert len(test) == size - len(train)
    assert train["date"].max() < test["date"].min()
    pd.testing.assert_frame_equal(pd.concat([train, test]), data)


def test_split_independence() -> None:
    data = make_daily_data()
    original = data.copy(deep=True)
    train, test = split_daily(data)
    train["quantity"] = 0
    test["quantity"] = 1
    pd.testing.assert_frame_equal(data, original)
