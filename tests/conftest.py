import mlflow
import pytest

from atlas import config, db

# The tests leave no traces in mlflow.db.
mlflow.tracing.disable()


@pytest.fixture(autouse=True)
def bank(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "atlas.db")
    db.reset()
