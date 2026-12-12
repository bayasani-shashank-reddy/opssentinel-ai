"""Application configuration loaded from environment variables."""

from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parents[2]
DATABASE_DIR = BASE_DIR / "database"
SKILLS_DIR = BASE_DIR / "skills"

DEFAULT_DB_PATH = DATABASE_DIR / "opssentinel.db"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_DB_PATH.as_posix()}")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()

CONFIDENCE_APPROVAL_THRESHOLD = float(os.getenv("CONFIDENCE_APPROVAL_THRESHOLD", "0.60"))
MAX_AGENT_RETRIES = int(os.getenv("MAX_AGENT_RETRIES", "1"))
AGENT_TIMEOUT_SECONDS = float(os.getenv("AGENT_TIMEOUT_SECONDS", "5.0"))
SANDBOX_TIMEOUT_SECONDS = float(os.getenv("SANDBOX_TIMEOUT_SECONDS", "5.0"))
