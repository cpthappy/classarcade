"""Konfiguration aus Umgebungsvariablen.

Defaults sind lokal und harmlos (localhost, kein Passwort). Echte Zugangsdaten
kommen ausschließlich aus der Umgebung oder der `.env` im Repo-Root.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# .env liegt im Repo-Root, egal ob der Prozess aus backend/ oder aus dem Root startet.
REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(REPO_ROOT / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = "postgresql+asyncpg://classarcade@localhost:5432/classarcade"
    fireworks_api_key: str = ""
    fireworks_base_url: str = "https://api.fireworks.ai/inference/v1"
    cors_origins: str = "http://localhost:3000"

    # Modelle pro Aufgabe. IDs im Fireworks-Katalog geprüft (15.12.2026).
    model_first: str = "accounts/fireworks/models/deepseek-v4p1-flash"
    model_questions: str = "accounts/fireworks/models/kimi-k3p1-pro"
    model_temperature: float = 0.7
    model_max_tokens: int = 800
    model_timeout_first_seconds: float = 20.0
    model_timeout_seconds: float = 60.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
