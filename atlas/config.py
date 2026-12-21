import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "data" / "docs"
DB_PATH = ROOT / "data" / "atlas.db"
SEED_PATH = ROOT / "data" / "seed.sql"
REQUESTS_TRAIN_PATH = ROOT / "data" / "requests_train.csv"
REQUESTS_TEST_PATH = ROOT / "data" / "requests_test.csv"

EMBEDDING_MODEL = "intfloat/multilingual-e5-small"
TOP_K = 4
# A passage with a lower score does not answer the question.
MIN_SCORE = 0.80

CLASSIFIER_BASE = "cmarkea/distilcamembert-base"
CLASSIFIER_DIR = ROOT / "models" / "request_classifier"

# Without a .env file, the LLM is the one served by LM Studio on this computer.
load_dotenv(ROOT / ".env")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:1234/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "lm-studio")
LLM_MODEL = os.getenv("LLM_MODEL", "ministral-3-3b-instruct-2512")
TEMPERATURE = 0.1
PROMPT_PATH = ROOT / "prompts" / "system_v1.md"

# LLM calls for one question, so that a confused model cannot loop forever.
MAX_STEPS = 5
# Past messages sent to the LLM. An even number, so that they start with a question.
HISTORY_SIZE = 8
