from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
import os

def load_dotenv(path: Path = Path(".env")) -> None:
    """Small, intentionally non-executing dotenv reader; real env wins."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if key.replace("_", "").isalnum() and key:
            if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
                value = value[1:-1]
            os.environ.setdefault(key, value)

@dataclass(frozen=True)
class Settings:
    data_mode: str = "demo"
    db_path: Path = Path("data/tennis_ai_demo.sqlite")
    predictor_url: str = "http://127.0.0.1:8000"
    llm_enabled: bool = False
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = field(default="", repr=False)
    llm_model: str = "gpt-4.1-mini"
    embedding_mode: str = "local"
    embedding_model: str = "text-embedding-3-small"
    index_path: Path = Path("data/knowledge_vectors.sqlite")
    timeout_seconds: float = 15.0
    max_tool_calls: int = 6

    @classmethod
    def from_env(cls) -> "Settings":
        load_dotenv()
        key = os.getenv("LLM_API_KEY") or os.getenv("OPENAI_API_KEY", "")
        mode = os.getenv("TENNIS_MODE", "demo").lower()
        db = os.getenv("TENNIS_DB_PATH", "tennis.db" if mode == "connected" else "data/tennis_ai_demo.sqlite")
        return cls(
            data_mode=mode, db_path=Path(db),
            predictor_url=os.getenv("TENNIS_PREDICTOR_URL", "http://127.0.0.1:8000").rstrip("/"),
            llm_enabled=os.getenv("LLM_ENABLED", "false").lower() in ("1","true","yes"),
            llm_base_url=os.getenv("LLM_BASE_URL","https://api.openai.com/v1").rstrip("/"),
            llm_api_key=key, llm_model=os.getenv("LLM_MODEL","gpt-4.1-mini"),
            embedding_mode=os.getenv("EMBEDDING_MODE","local").lower(),
            embedding_model=os.getenv("EMBEDDING_MODEL","text-embedding-3-small"),
            index_path=Path(os.getenv("VECTOR_INDEX_PATH","data/knowledge_vectors.sqlite")),
            timeout_seconds=float(os.getenv("REQUEST_TIMEOUT_SECONDS","15")),
        )

    def validate(self):
        if self.data_mode not in {"demo","connected"}:
            raise ValueError("TENNIS_MODE must be demo or connected")
        if self.embedding_mode not in {"local","api"}:
            raise ValueError("EMBEDDING_MODE must be local or api")
        if self.embedding_mode == "api" and not self.llm_enabled:
            raise ValueError("API embeddings require LLM_ENABLED=true")
        if self.data_mode == "connected" and not self.db_path.is_file():
            raise ValueError("TENNIS_DB_PATH must point to the existing predictor's SQLite database")
        if not 1 <= self.timeout_seconds <= 120:
            raise ValueError("REQUEST_TIMEOUT_SECONDS must be 1-120")
