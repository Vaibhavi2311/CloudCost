"""Application settings. Values come from the environment or .env, never code."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(BASE_DIR.parent / ".env", BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Cloud Cost Intelligence Platform"
    environment: str = "development"
    api_prefix: str = "/api"
    secret_key: str = "dev-only-change-me-please-32-chars"
    access_token_expire_minutes: int = 720
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    database_url: str = f"sqlite:///{BASE_DIR / 'cloudcost.db'}"

    demo_mode: bool = True
    allow_real_execution: bool = False
    max_single_action_savings: float = 5000.0

    idle_cpu_threshold: float = 5.0
    oversized_cpu_p95_threshold: float = 25.0
    utilization_window_days: int = 14

    redis_url: str = "redis://localhost:6379/0"
    celery_task_always_eager: bool = True

    llm_provider: str = "auto"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: float = 25.0

    seed_admin_email: str = "admin@cloudcost.dev"
    seed_admin_password: str = "Admin#12345"
    seed_analyst_email: str = "analyst@cloudcost.dev"
    seed_analyst_password: str = "Analyst#12345"
    seed_viewer_email: str = "viewer@cloudcost.dev"
    seed_viewer_password: str = "Viewer#12345"

    @field_validator("database_url")
    @classmethod
    def _normalize_db_url(cls, value: str) -> str:
        """Accept the plain URL that hosts such as Render, Railway and Heroku give us."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg2://" + value[len(prefix):]
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_api_key) and self.llm_provider.lower() != "none"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
