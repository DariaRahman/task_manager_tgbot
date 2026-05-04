"""
Утилиты для ответов бота: короткая дата и безопасный HTML.

Почему h(): при parse_mode=HTML символы <>& из текста пользователя ломают разметку
и могут привести к ошибке отправки или «странному» виду.
"""

from __future__ import annotations

import html
from datetime import datetime, timezone


def h(text: str) -> str:
    """Экранирование для вставки пользовательского текста в HTML-сообщение."""
    return html.escape(text, quote=True)


def format_short_datetime(iso_utc: str) -> str:
    """
    БД хранит created_at как ISO8601 строку (UTC).
    В чате показываем компактно: день.месяц.год · часы:минуты (2-значный год).
    """
    if not iso_utc:
        return "—"
    try:
        s = iso_utc.replace("Z", "+00:00")
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.strftime("%d.%m.%y · %H:%M")
    except (ValueError, TypeError):
        cut = iso_utc.replace("T", " ")
        return cut[:14] if len(cut) >= 14 else cut
