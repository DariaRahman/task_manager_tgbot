"""
Точка входа приложения.

Здесь поднимается бот (long polling), подключаются middleware и роутер с хендлерами.
Порядок важен: сначала настройки и БД, затем клиент Telegram, затем dispatcher.
"""

from __future__ import annotations

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from app.config import load_settings
from app.handlers import router
from app.hf_hub_http import configure_insecure_hf_hub
from app.middlewares import SettingsMiddleware
from app.storage import init_db
from app.telegram_session import TelegramAiohttpSession


async def _run() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    settings = load_settings()

    # До первого обращения к Hugging Face (скачивание Whisper) — если TLS ломается за прокси.
    if not settings.telegram_ssl_verify:
        configure_insecure_hf_hub()

    init_db(settings.db_path)

    # HTML: в хендлерах можно использовать <b>, <i>, <code> и т.д.; пользовательский текст всё равно экранируем.
    _defaults = DefaultBotProperties(parse_mode=ParseMode.HTML)
    if settings.telegram_ssl_verify:
        bot = Bot(settings.bot_token, default=_defaults)
    else:
        logging.warning(
            "Проверка TLS отключена для Telegram API и Hugging Face Hub (TELEGRAM_SSL_VERIFY не включён). "
            "В открытой сети задайте TELEGRAM_SSL_VERIFY=1 в .env."
        )
        # Кастомная aiohttp-сессия: иначе на части корпоративных сетей падает SSL к api.telegram.org.
        bot = Bot(
            settings.bot_token,
            session=TelegramAiohttpSession(),
            default=_defaults,
        )

    dp = Dispatcher()
    # Каждому хендлеру сообщений в data["settings"] попадёт один общий объект настроек.
    dp.message.middleware(SettingsMiddleware(settings))
    dp.include_router(router)

    await dp.start_polling(bot)


def main() -> None:
    # На Windows по умолчанию ProactorEventLoop; для aiohttp/aiogram надёжнее selector (особенно старые версии).
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(_run())


if __name__ == "__main__":
    main()
