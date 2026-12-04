import math
from pathlib import Path

import pytest

from stockpilot_ml.models.smoke import run_smoke

pytestmark = pytest.mark.integration


def test_smoke(tmp_path: Path) -> None:
    result = run_smoke(tmp_path)
    assert result["train_rows"] == 292
    assert result["test_rows"] == 73
    assert result["round_trip"] == "PASS"
    assert result["reproducibility"] == "PASS"
    assert not list(tmp_path.iterdir())
    assert result["seed"] == 42
    for name in ("baseline", "lightgbm"):
        metrics = result[name]
        assert isinstance(metrics, dict)
        assert set(metrics) == {"mae", "rmse"}
        for value in metrics.values():
            assert isinstance(value, float)
            assert math.isfinite(value)
            assert value >= 0
        assert metrics["rmse"] >= metrics["mae"] - 1e-10
