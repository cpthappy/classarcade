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
    # Pre-Ping kostet pro Checkout eine Extra-Query; bei Bedarf per Env abschaltbar.
    db_pool_pre_ping: bool = True
    fireworks_api_key: str = ""
    fireworks_base_url: str = "https://api.fireworks.ai/inference/v1"
    cors_origins: str = "http://localhost:3000"

    # Der Nexus-Plan erlaubt nur den Router (direkte Modell-IDs → 403).
    # Der Router wählt pro Aufruf ein offenes Modell (z. B. glm-5p3-flash).
    model_first: str = "nexus"
    model_questions: str = "nexus"
    model_temperature: float = 0.7
    model_max_tokens: int = 2048
    # Router wählt sonst Reasoning Modelle, deren Denktokens das Budget fressen.
    model_reasoning_effort: str = "none"
    model_timeout_first_seconds: float = 20.0
    model_timeout_seconds: float = 60.0
    # Versuche pro Modellaufruf inklusive erstem (Timeouts, 429, 5xx); 3 heißt 2 Wiederholungen.
    model_retry_attempts: int = 3
    model_retry_backoff_seconds: float = 0.5

    # In-Memory-Rate-Limit pro Stunde (docs/api.md §9, entschieden 15.12.2026).
    rate_limit_games_per_hour: int = 5
    rate_limit_regenerate_per_hour: int = 20
    # 30 Schüler:innen hinter einem Schul-NAT erzeugen leicht > 200 Antworten/Stunde.
    rate_limit_answers_per_hour: int = 2000

    # DoS-Schutz (global/per IP, In-Memory).
    rate_limit_requests_per_minute: int = 600
    rate_limit_sse_streams_per_ip: int = 60
    rate_limit_sse_streams_global: int = 500
    sse_max_stream_seconds: float = 300.0
    max_request_bytes: int = 6 * 1024 * 1024
    model_max_concurrency: int = 10

    # Globales Tagesbudget gegen verteilte Angriffe (#32).
    budget_games_per_day: int = 200
    budget_answers_per_day: int = 50_000

    # Verfalls-Job (#15): wie oft abgelaufene Spiele/Antworten gelöscht werden.
    cleanup_interval_seconds: float = 21600.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
