import json
from pathlib import Path

from stockpilot_ml.models.smoke import run_smoke

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    print(json.dumps(run_smoke(root / "artifacts"), indent=2, allow_nan=False))
