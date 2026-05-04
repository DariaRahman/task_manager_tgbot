"""
Настройка HTTP-клиента библиотеки huggingface_hub.

Проблема: при корпоративном SSL-прокси стандартный httpx проверяет цепочку сертификатов
и падает при скачивании модели Whisper. Решение — свои фабрики клиентов с verify=False.

Важно: event_hooks копируем с оригинала HF — там логирование, offline-режим и т.д.
"""

from __future__ import annotations

import httpx
from huggingface_hub import set_async_client_factory, set_client_factory
from huggingface_hub.utils._http import (
    async_hf_request_event_hook,
    async_hf_response_event_hook,
    hf_request_event_hook,
)


def configure_insecure_hf_hub() -> None:
    """Подменяет глобальные фабрики HF Hub до любых вызовов snapshot_download / download."""
    def client_factory() -> httpx.Client:
        return httpx.Client(
            verify=False,
            event_hooks={"request": [hf_request_event_hook]},
            follow_redirects=True,
            timeout=None,
        )

    def async_client_factory() -> httpx.AsyncClient:
        return httpx.AsyncClient(
            verify=False,
            event_hooks={
                "request": [async_hf_request_event_hook],
                "response": [async_hf_response_event_hook],
            },
            follow_redirects=True,
            timeout=None,
        )

    set_client_factory(client_factory)
    set_async_client_factory(async_client_factory)
