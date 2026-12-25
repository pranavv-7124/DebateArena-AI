"""Settings, read from the environment (or a .env file) once at start-up."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    model: str = os.getenv("DEBATE_MODEL", "ollama_chat/gemma3:4b")
    judge_model: str = os.getenv("JUDGE_MODEL", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
    gemini_ready: bool = bool(os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY"))
    ollama_host: str = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434").rstrip("/")
    context_tokens: int = int(os.getenv("CONTEXT_TOKENS", "8192"))
    database: Path = Path(os.getenv("DEBATE_DB", str(ROOT / "data" / "debates.db")))
    wikipedia_api: str = os.getenv(
        "WIKIPEDIA_API", "https://en.wikipedia.org/w/api.php"
    )
    floor_question_seconds: float = float(os.getenv("FLOOR_QUESTION_SECONDS", "60"))
    # With voices on, people are still listening when the question opens.
    listening_seconds: float = float(os.getenv("LISTENING_SECONDS", "1200"))
    human_turn_seconds: float = float(os.getenv("HUMAN_TURN_SECONDS", "1800"))
    max_running: int = int(os.getenv("MAX_RUNNING_DEBATES", "2"))


settings = Settings()
