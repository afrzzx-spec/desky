import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
DATA = ROOT / "data"
MODEL = "qwen2.5:3b-instruct"
EMBEDDER = os.getenv("MINILM_PATH") or "sentence-transformers/all-MiniLM-L6-v2"
SIZE = int(os.getenv("CHUNK_SIZE", "300"))
OVERLAP = int(os.getenv("CHUNK_OVERLAP", "50"))
MIN_SCORE = float(os.getenv("MIN_SIMILARITY", "0.30"))
BATCH = 16
TOP_K = 4
RAG_CANDIDATES = max(TOP_K, int(os.getenv("RAG_CANDIDATES", "12")))

class AppError(Exception):
    """An actionable message safe to display in the UI."""
