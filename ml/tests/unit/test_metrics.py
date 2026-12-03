import numpy as np
import pytest

from stockpilot_ml.evaluation.metrics import regression_metrics


def test_metrics() -> None:
    result = regression_metrics(np.array([1.0, 3.0]), np.array([2.0, 2.0]))
    assert result == {"mae": 1.0, "rmse": 1.0}


@pytest.mark.parametrize("predicted", [[1.0], [1.0, float("nan")], [1.0, float("inf")]])
def test_invalid_metrics(predicted: list[float]) -> None:
    with pytest.raises(ValueError):
        regression_metrics(np.array([1.0, 2.0]), np.array(predicted))
