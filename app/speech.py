"""
Распознавание речи через faster-whisper (локальная модель).

Важно: загрузка модели и transcribe — тяжёлые CPU-операции, поэтому sync-обёртка
запускается в отдельном потоке (asyncio.to_thread), чтобы не блокировать event loop бота.
"""

from __future__ import annotations

import asyncio
from functools import lru_cache
from typing import Any


@lru_cache(maxsize=4)
def _load_model(model_name: str):
    """
    Кэширует WhisperModel по имени модели (tiny/base/…).
    Импорт faster_whisper внутри функции — чтобы при старте бота не тянуть тяжёлую библиотеку зря.
    """
    from faster_whisper import WhisperModel

    return WhisperModel(model_name, device="cpu", compute_type="int8")


def transcribe_file_sync(
    path: str,
    model_name: str,
    language: str | None = "ru",
) -> str:
    """Синхронно: файл на диске → одна строка текста (сегменты склеиваются пробелом)."""
    model = _load_model(model_name)
    opts: dict[str, Any] = {"vad_filter": True}
    if language:
        opts["language"] = language
    segments, _info = model.transcribe(path, **opts)
    parts: list[str] = []
    for seg in segments:
        t = (seg.text or "").strip()
        if t:
            parts.append(t)
    return " ".join(parts).strip()


async def transcribe_file(
    path: str,
    model_name: str,
    language: str | None = "ru",
) -> str:
    """Async-обёртка: выполняет transcribe_file_sync в пуле потоков по умолчанию."""
    return await asyncio.to_thread(transcribe_file_sync, path, model_name, language)
