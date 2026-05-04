"""
Запуск пакета: из **корня репозитория** (папка test_task, не внутри app/).

    python -m app

Эквивалентно ``python -m app.main``. Из каталога ``app/`` команда ``python -m main``
не сработает: Python не видит пакет ``app`` на sys.path.
"""

from __future__ import annotations

from app.main import main

if __name__ == "__main__":
    main()
