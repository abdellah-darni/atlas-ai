from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "data" / "docs"
DB_PATH = ROOT / "data" / "atlas.db"
SEED_PATH = ROOT / "data" / "seed.sql"

EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
TOP_K = 4
