from pathlib import Path

from stockpilot_ml.models.smoke import run_smoke


def test_smoke(tmp_path: Path) -> None:
    result = run_smoke(tmp_path)
    assert result["train_rows"] == 292
    assert result["test_rows"] == 73
    assert result["round_trip"] == "PASS"
    assert result["reproducibility"] == "PASS"
    assert not list(tmp_path.iterdir())
