"""Application settings, read from environment variables (or a .env file)."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env = BASE_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()


# Placeholder secrets that ship in this repository (config defaults, .env.example,
# docker-compose). They are public, so a token signed with one can be forged.
PUBLIC_JWT_SECRETS = {
    "dev-only-secret-change-me-in-production-0123456789",
    "change-me-to-a-long-random-string-of-32-plus-chars",
}
MIN_SECRET_LEN = 32


class Settings:
    def __init__(self) -> None:
        self.app_name = "Insurance-Aware Healthcare Navigator"
        # "development" allows the built-in demo secrets; anything else (e.g. "production") does not.
        self.app_env = os.getenv("APP_ENV", "development").strip().lower()
        self.database_url = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'navigator.db'}")
        self.log_format = os.getenv("LOG_FORMAT", "text").strip().lower()  # text | json
        self.log_level = os.getenv("LOG_LEVEL", "INFO")
        self.jwt_secret = os.getenv("JWT_SECRET", "dev-only-secret-change-me-in-production-0123456789")
        self.jwt_minutes = int(os.getenv("JWT_MINUTES", "480"))
        # Failed-login throttling: N failures per account+IP within the window blocks that pair.
        self.login_max_failures = int(os.getenv("LOGIN_MAX_FAILURES", "5"))
        self.login_window_s = int(os.getenv("LOGIN_WINDOW_SECONDS", "900"))
        self.upload_dir = Path(os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads")))
        self.model_dir = Path(os.getenv("MODEL_DIR", str(BASE_DIR / "models")))
        self.cors_origins = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        # LLM: used only when ANTHROPIC_API_KEY (or another Anthropic credential) is configured.
        self.llm_enabled = os.getenv("LLM_ENABLED", "auto")  # auto | on | off
        self.llm_model = os.getenv("LLM_MODEL", "claude-opus-5-5")
        # Dense retrieval: "fastembed" (ONNX MiniLM, downloads once) or "lsa" (TF-IDF + SVD, offline)
        self.dense_backend = os.getenv("DENSE_BACKEND", "lsa")
        self.rrf_k = 60
        self.top_k = 4
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.model_dir.mkdir(parents=True, exist_ok=True)

    @property
    def is_development(self) -> bool:
        return self.app_env == "development"

    def require_secure(self) -> None:
        """Refuse to start outside development with a public or weak JWT secret."""
        if self.is_development:
            return
        if self.jwt_secret in PUBLIC_JWT_SECRETS or len(self.jwt_secret) < MIN_SECRET_LEN:
            raise RuntimeError(
                f"APP_ENV={self.app_env}: set JWT_SECRET to a random string of at least "
                f"{MIN_SECRET_LEN} characters (the repository defaults are public)."
            )

    @property
    def use_llm(self) -> bool:
        if self.llm_enabled == "off":
            return False
        if self.llm_enabled == "on":
            return True
        return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


@lru_cache
def get_settings() -> Settings:
    return Settings()
