# Telegram: таск-менеджер с распознаванием речи

Бот на **Python** (**aiogram 3**), **SQLite** для задач, **faster-whisper** для голоса. Полное ТЗ: [TZ.md](TZ.md).

## Требования

- Python 3.10+
- Код в репозитории: GitHub
- Хранение данных (задач): SQLite, файл tasks.db внутри проекта

## Виртуальное окружение и библиотеки

### Зачем отдельное окружение (`venv`)

Пакеты ставятся **в папку проекта** (например `.venv`), а не в «глобальный» Python. Так версии библиотек **не конфликтуют** с другими проектами на той же машине, и проще **воспроизвести** окружение по `requirements.txt`.

### Создание и активация

Из **корня репозитория** (где лежит `requirements.txt`):

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

В начале строки терминала появится префикс `(.venv)` — значит, `pip` и `python` используют это окружение.

### Установка зависимостей

```powershell
pip install -r requirements.txt
```

Файл фиксирует **прямые** зависимости проекта. Вместе с ними `pip` поставит **транзитивные** (например у `aiogram` подтянется `aiohttp` для HTTP к Telegram API).

### Для чего каждая библиотека в `requirements.txt`

| Пакет | Зачем в проекте |
|-------|------------------|
| **aiogram** | Асинхронный фреймворк для Telegram Bot API: long polling, хендлеры, скачивание файлов, middleware. |
| **python-dotenv** | Читает файл `.env` и подставляет переменные в окружение — удобно хранить `BOT_TOKEN` вне кода. |
| **faster-whisper** | Локальное распознавание речи: голос → текст. При первом запуске качает веса с Hugging Face. |
| **requests** | HTTP-клиент; **явно** указан, потому что часть кода **faster-whisper** / Hugging Face его импортирует — на части установок пакет не подтягивается как транзитивная зависимость, без него падает импорт. |

Остальное (SQLite, `asyncio`, работа с датой) — из **стандартной библиотеки** Python, отдельно не ставится.

## Быстрый старт

```powershell
cd d:\AdvinProjects\test_task
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# В .env укажите BOT_TOKEN от @BotFather
python -m app.main
# то же самое:
python -m app
```

Запускайте **из корня проекта** (`test_task`), а не из папки `app/`. Иначе импорт `from app.config ...` падает с `No module named 'app'`.

Переменные окружения (см. `.env.example`):

| Переменная | Обязательно | Описание |
|------------|-------------|----------|
| `BOT_TOKEN` | да | Токен Telegram-бота |
| `DB_PATH` | нет | Путь к SQLite (по умолчанию `tasks.db`) |
| `WHISPER_MODEL` | нет | `tiny` или `base` (по умолчанию `tiny`) |
| `WHISPER_LANGUAGE` | нет | Код языка для Whisper, по умолчанию **`ru`**. Значение **`auto`** — как раньше, только автоопределение (часто путает короткие фразы) |
| `MAX_VOICE_SECONDS` | нет | Макс. длительность голоса (по умолчанию `120`) |
| `TELEGRAM_SSL_VERIFY` | нет | `1` — проверять TLS к **Telegram** и **Hugging Face** (скачивание Whisper); по умолчанию проверка **выключена** (корпоративный прокси) |

Первый запуск распознавания скачает веса модели с Hugging Face (нужен интернет).

## Команды бота

- `/start`, `/help` — справка  
- Любой текст — новая задача  
- Голосовое или аудио-документ — распознавание → задача  
- `/tasks` — активные задачи  
- `/done N` — закрыть задачу `N`

## Линтер (чистота кода)

```powershell
pip install ruff
ruff check app
```

Правила задаются в `pyproject.toml` (стиль, импорты).

## Структура проекта

Каталог **`app/`** — код бота (импортируется как пакет `app`). В корне репозитория лежат `README.md`, `TZ.md`, `requirements.txt`, `.env.example`, файл БД и т.д.

| Файл | Назначение |
|------|------------|
| **`__init__.py`** | Помечает каталог как Python-пакет `app` (может быть пустым). |
| **`__main__.py`** | Запуск из корня: `python -m app` — вызывает `main()` из `main.py`. |
| **`main.py`** | Точка входа: логирование, `load_settings`, при необходимости ослабление TLS для HF Hub, `init_db`, создание `Bot`/`Dispatcher`, middleware, `start_polling`. |
| **`config.py`** | Чтение `.env`/переменных окружения, объект **`Settings`** (токен, путь к БД, модель и язык Whisper, лимит голоса, флаг `TELEGRAM_SSL_VERIFY`). |
| **`handlers.py`** | Все обработчики aiogram: `/start`, `/help`, `/tasks`, `/done`, текст → задача, голос/аудио → скачивание → распознавание → задача, неизвестные команды. HTML-ответы, экранирование текста через `formatting`. |
| **`storage.py`** | Работа с SQLite: создание таблицы **`tasks`**, добавление/список/закрытие задач по **`chat_id`**. |
| **`speech.py`** | Загрузка **`faster_whisper.WhisperModel`** (с кэшем), синхронное **`transcribe`**, обёртка **`transcribe_file`** в **`asyncio.to_thread`**, чтобы не блокировать event loop. |
| **`middlewares.py`** | **`SettingsMiddleware`**: перед каждым message-хендлером кладёт **`settings`** в `data` для внедрения в сигнатуру хендлера. |
| **`formatting.py`** | **`h()`** — экранирование текста для HTML; **`format_short_datetime()`** — короткий вывод даты из ISO8601 для списка задач. |
| **`hf_hub_http.py`** | При отключённой проверке TLS — подмена httpx-клиента **Hugging Face Hub** (`verify=False`), чтобы скачивание модели Whisper работало за корпоративным прокси. |
| **`telegram_session.py`** | Кастомная aiohttp-сессия aiogram с **`ssl=False`** к **api.telegram.org**, если в `.env` не включена строгая проверка TLS. |

**`TZ.md`** (в корне репозитория, не внутри `app/`) — техническое задание на проект.

## Пошаговая реализация (как собран проект)

1. **ТЗ и каркас** — `TZ.md`, `requirements.txt`, `.gitignore`, `.env.example`.
2. **Конфиг** — `app/config.py`: загрузка `BOT_TOKEN`, пути к БД, имя модели Whisper.
3. **Хранилище** — `app/storage.py`: таблица `tasks`, `init_db`, `add_task`, `list_open_tasks`, `complete_task`.
4. **Речь** — `app/speech.py`: ленивая загрузка `WhisperModel`, `transcribe_file` через `asyncio.to_thread`, чтобы не блокировать бота.
5. **Хендлеры** — `app/handlers.py`: команды, текст, голос/аудио, скачивание во временный файл, лимит длительности голоса.
6. **Сборка** — `app/middlewares.py` + `app/main.py`: middleware с `Settings`, `Dispatcher`, `start_polling`.
7. **Документация** — этот `README` и проверка импорта/БД локально.

## Полезные ссылки

### Telegram

- [Документация Bot API](https://core.telegram.org/bots/api) — типы сообщений (`Message`, `Voice`, `Document`), методы `getFile`, скачивание файлов, лимиты.
- [Введение в ботов](https://core.telegram.org/bots) — как устроены боты и токены.
- [@BotFather](https://t.me/BotFather) — создание бота и выдача `BOT_TOKEN`.
- [Разметка HTML в сообщениях](https://core.telegram.org/bots/api#html-style) — какие теги разрешены при `parse_mode=HTML`.

### aiogram 3

- [Документация aiogram](https://docs.aiogram.dev/en/latest/) — `Router`, фильтры, `Dispatcher`, polling.
- [Руководство «Бот с нуля»](https://docs.aiogram.dev/en/latest/dispatcher/index.html) — цепочка обработки апдейтов, middleware.

### Конфигурация и окружение

- [python-dotenv](https://pypi.org/project/python-dotenv/) — загрузка переменных из `.env`.

### База данных

- [sqlite3 в стандартной библиотеке](https://docs.python.org/3/library/sqlite3.html) — подключение, `execute`, параметры, `row_factory`.
- [Язык SQL в SQLite](https://www.sqlite.org/lang.html) — `CREATE TABLE`, `INSERT`, `SELECT`, `UPDATE`.

### Распознавание речи

- [faster-whisper (GitHub)](https://github.com/SYSTRAN/faster-whisper) — установка, имена моделей (`tiny`, `base`, …), API `WhisperModel.transcribe`.
- [ctranslate2 / модели на Hugging Face](https://huggingface.co/Systran) — откуда качаются веса при первом запуске.
- [huggingface_hub](https://huggingface.co/docs/huggingface_hub/index) — кэш моделей, переменные окружения при проблемах с сетью.

### Асинхронность в Python

- [asyncio.to_thread](https://docs.python.org/3/library/asyncio-task.html#asyncio.to_thread) — зачем выносить тяжёлый sync-код из event loop.

### Git

- [GitHub Docs: создание репозитория](https://docs.github.com/en/repositories/creating-and-managing-repositories/creating-a-new-repository)
- [Официальная книга Pro Git (на русском)](https://git-scm.com/book/ru/v2) — базовые команды и модель данных.
- [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/#summary) — соглашение о формате сообщений коммитов (`feat:`, `fix:`, scope, breaking changes); удобно для истории и автоматизации.

## GitHub

Создайте репозиторий на GitHub и выполните:

```powershell
git init
git add .
git commit -m "Initial commit: Telegram task bot with speech"
git branch -M main
git remote add origin https://github.com/<user>/<repo>.git
git push -u origin main
```

Не коммитьте `.env` и файл БД (`*.db`).
