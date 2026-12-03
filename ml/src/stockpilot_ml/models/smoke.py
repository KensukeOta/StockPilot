"""Local synthetic regression check; not a production forecast model."""

from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
from lightgbm import LGBMRegressor
from numpy.typing import NDArray
from sklearn.dummy import DummyRegressor

from stockpilot_ml.evaluation.metrics import regression_metrics
from stockpilot_ml.preprocessing.synthetic import (
    FEATURES,
    SEED,
    make_daily_data,
    split_daily,
)


def run_smoke(artifact_dir: Path) -> dict[str, object]:
    train, test = split_daily(make_daily_data())
    x_train, x_test = train[FEATURES], test[FEATURES]
    y_train = train["quantity"].to_numpy(dtype=np.float64)
    y_test = test["quantity"].to_numpy(dtype=np.float64)
    baseline = DummyRegressor(strategy="mean").fit(x_train, y_train)
    base_pred = np.asarray(baseline.predict(x_test), dtype=np.float64)

    def fit_model() -> LGBMRegressor:
        model = LGBMRegressor(
            n_estimators=30,
            random_state=SEED,
            n_jobs=1,
            deterministic=True,
            force_col_wise=True,
            verbosity=-1,
        )
        model.fit(x_train, y_train)
        return model

    def predict(model: LGBMRegressor) -> NDArray[np.float64]:
        return np.asarray(model.predict(x_test), dtype=np.float64)

    model = fit_model()
    prediction = predict(model)
    np.testing.assert_allclose(prediction, predict(fit_model()), rtol=0, atol=1e-10)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    # Load only the artifact just written in a private temporary directory.
    with TemporaryDirectory(prefix="smoke-", dir=artifact_dir) as directory:
        path = Path(directory) / "model.joblib"
        joblib.dump(model, path)
        restored = joblib.load(path)
        if not isinstance(restored, LGBMRegressor):
            raise TypeError("Unexpected model type")
        np.testing.assert_allclose(prediction, predict(restored), rtol=0, atol=1e-10)
    return {
        "seed": SEED,
        "train_rows": len(train),
        "test_rows": len(test),
        "baseline": regression_metrics(y_test, base_pred),
        "lightgbm": regression_metrics(y_test, prediction),
        "reproducibility": "PASS",
        "round_trip": "PASS",
    }
