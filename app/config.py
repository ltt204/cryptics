"""Settings, read once from the environment."""
import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

ZENDESK_ARTICLES_URL = "https://support.optisigns.com/api/v2/help_center/en-us/articles.json?per_page=100"

VECTOR_STORE_NAME = os.getenv("VECTOR_STORE_NAME", "kb-support-articles")
OUTPUT_DIR = Path(os.getenv("OUT_DIR", "out"))
MAX_ARTICLES = int(os.getenv("MAX_ARTICLES", "0")) or None  # None = all; set a number for a quick test run
ASSISTANT_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

UPLOAD_WORKERS = 8

# Static chunking: 800-token chunks, 200 overlap. Articles are short and heading-structured,
# so a chunk is roughly one section and the overlap keeps steps from being cut in half.
CHUNK_MAX_TOKENS = 800
CHUNK_OVERLAP_TOKENS = 200
