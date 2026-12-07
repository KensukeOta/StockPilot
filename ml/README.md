# StockPilot ML

需要予測の独立した開発基盤。Phase 3-Gでは人工データによる環境検証のみを行う。

## セットアップ

`ml/` で実行する。Python 3.12.16、uv 0.13.13を使用する。

```bash
uv sync --locked --group notebook
uv run --locked python --version
uv run --locked python scripts/smoke_test.py
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked mypy
uv run --locked pytest --cov=stockpilot_ml --cov-report=term-missing
uv run --locked --group notebook jupyter lab --ip=127.0.0.1 --no-browser
```

Notebookは `notebooks/00_environment_check.ipynb` を開き、ML環境のPythonカーネルで実行する。出力を消去してから保存する。

詳細は [機械学習開発環境](../docs/development/ml-development.md) を参照。

CIの実行仕様は[CI運用ガイド](../docs/development/ci.md)を参照。
