"""
Middleware в aiogram — «прослойка» между входящим апдейтом и хендлером.

Здесь мы один раз кладём настройки в словарь data; aiogram по имени параметра
(`settings: Settings`) подставит их в каждый хендлер сообщений.
"""

from __future__ import annotations

from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from app.config import Settings


class SettingsMiddleware(BaseMiddleware):
    """Добавляет в data ключ "settings" для всех message-хендлеров ниже по цепочке."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        data["settings"] = self._settings
        return await handler(event, data)
