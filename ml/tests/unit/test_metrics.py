import numpy as np
import pytest

from stockpilot_ml.evaluation.metrics import regression_metrics

pytestmark = pytest.mark.unit


def test_metrics() -> None:
    result = regression_metrics(np.array([1.0, 3.0]), np.array([2.0, 2.0]))
    assert result == {"mae": 1.0, "rmse": 1.0}


@pytest.mark.parametrize("predicted", [[1.0], [1.0, float("nan")], [1.0, float("inf")]])
def test_invalid_metrics(predicted: list[float]) -> None:
    with pytest.raises(ValueError):
        regression_metrics(np.array([1.0, 2.0]), np.array(predicted))


def test_exact_predictions() -> None:
    values = np.array([0.0, 2.0, 5.0])
    assert regression_metrics(values, values) == {"mae": 0.0, "rmse": 0.0}


def test_unequal_errors() -> None:
    result = regression_metrics(np.array([0.0, 0.0]), np.array([0.0, 4.0]))
    assert result["mae"] == pytest.approx(2.0)
    assert result["rmse"] == pytest.approx(np.sqrt(8.0))


@pytest.mark.parametrize("value", [float("nan"), float("inf"), -float("inf")])
def test_nonfinite_actual(value: float) -> None:
    with pytest.raises(ValueError, match="Nonfinite values"):
        regression_metrics(np.array([value]), np.array([1.0]))


def test_empty_arrays() -> None:
    with pytest.raises(ValueError, match="nonempty"):
        regression_metrics(
            np.array([], dtype=np.float64), np.array([], dtype=np.float64)
        )


def test_multidimensional_arrays() -> None:
    with pytest.raises(ValueError, match="one-dimensional"):
        regression_metrics(np.array([[1.0]]), np.array([[1.0]]))
