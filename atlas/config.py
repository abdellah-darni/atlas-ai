from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "data" / "docs"

EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
TOP_K = 4
