import sqlite3
from contextlib import closing

from atlas import config


def execute(sql, *params):
    with closing(sqlite3.connect(config.DB_PATH)) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(sql, params)
        rows = [dict(row) for row in cursor]
        conn.commit()
    # Only a statement that returns rows, such as SELECT, has a description.
    return rows if cursor.description else cursor.rowcount


def reset():
    config.DB_PATH.unlink(missing_ok=True)
    with closing(sqlite3.connect(config.DB_PATH)) as conn:
        conn.executescript(config.SEED_PATH.read_text(encoding="utf-8"))


if __name__ == "__main__":
    reset()
