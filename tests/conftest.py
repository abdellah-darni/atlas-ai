import pytest

from atlas import config, db


@pytest.fixture(autouse=True)
def bank(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "atlas.db")
    db.reset()
