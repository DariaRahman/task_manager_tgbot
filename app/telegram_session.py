"""
Кастомная HTTP-сессия aiogram (aiohttp) для запросов к api.telegram.org.

Базовый AiohttpSession выставляет ssl=context с certifi. Здесь заменяем на ssl=False,
чтобы работать за прокси, который подставляет свой сертификат (MITM).
Включить обычную проверку: TELEGRAM_SSL_VERIFY=1 в .env — тогда эта сессия не используется.
"""

from __future__ import annotations

from typing import Any

from aiogram.client.session.aiohttp import AiohttpSession


class TelegramAiohttpSession(AiohttpSession):
    """Не проверяет TLS-сертификат удалённого сервера (только для доверенной среды / отладки)."""

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._connector_init = dict(self._connector_init)
        self._connector_init["ssl"] = False
