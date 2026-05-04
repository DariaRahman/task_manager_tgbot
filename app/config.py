"""
Загрузка настроек из переменных окружения и .env.

Правило для джуна: секреты (BOT_TOKEN) не храним в коде — только в .env,
который в .gitignore и не попадает в репозиторий.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

# Подхватывает файл .env из текущей рабочей директории при импорте модуля.
load_dotenv()


def _env_bool(name: str, *, default: bool) -> bool:
    """Читает флаг вида 1/0, true/false из окружения; пустая строка = default."""
    v = os.getenv(name)
    if v is None or not str(v).strip():
        return default
    return str(v).strip().lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    """Неизменяемый снимок настроек: удобно передавать в хендлеры без глобальных переменных."""

    bot_token: str
    db_path: str
    whisper_model: str
    # Код языка для Whisper (например "ru") или None = автоопределение (хуже на коротких фразах).
    whisper_language: str | None
    max_voice_seconds: int
    # True = строгая проверка TLS к Telegram и Hugging Face; False = типичный обход корпоративного MITM.
    telegram_ssl_verify: bool


def load_settings() -> Settings:
    """Собирает Settings из os.environ. Падает с понятной ошибкой, если нет токена."""
    token = os.getenv("BOT_TOKEN", "").strip()
    if not token:
        raise RuntimeError("BOT_TOKEN is not set. Copy .env.example to .env and fill BOT_TOKEN.")

    _lang = (os.getenv("WHISPER_LANGUAGE", "ru") or "").strip().lower()
    whisper_language: str | None = None if _lang in ("", "auto") else _lang

    return Settings(
        bot_token=token,
        db_path=os.getenv("DB_PATH", "tasks.db").strip() or "tasks.db",
        whisper_model=(os.getenv("WHISPER_MODEL", "tiny").strip() or "tiny"),
        whisper_language=whisper_language,
        max_voice_seconds=int(os.getenv("MAX_VOICE_SECONDS", "20")),
        telegram_ssl_verify=_env_bool("TELEGRAM_SSL_VERIFY", default=False),
    )
