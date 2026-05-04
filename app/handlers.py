"""
Обработчики входящих сообщений Telegram (команды, текст, голос, аудио-документ).

Как устроен aiogram 3:
- Router регистрирует хендлеры; первый подошедший по фильтрам обрабатывает апдейт.
- Поэтому конкретные команды (/start, /help, …) объявлены выше, а «любой текст с /»
  в конце — ловит только неизвестные команды.
"""

from __future__ import annotations

import logging
import os
import tempfile

from aiogram import Bot, F, Router
from aiogram.filters import BaseFilter, Command, CommandStart
from aiogram.types import Message

from app.config import Settings
from app.formatting import format_short_datetime, h
from app.speech import transcribe_file
from app.storage import add_task, complete_task, list_open_tasks

logger = logging.getLogger(__name__)

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    """/start — первое знакомство; текст с HTML (parse_mode задан на Bot)."""
    await message.answer(
        "👋 <b>Привет!</b>\n"
        "Я веду ваши <b>задачи</b>: напишите текстом или отправьте 🎤 <b>голос</b> — "
        "распознаю и сохраню.\n\n"
        "<b>Быстрые команды</b>\n"
        " • <code>/tasks</code> — открытые задачи\n"
        " • <code>/done N</code> — закрыть по номеру\n"
        " • <code>/help</code> — полная справка"
    )


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    """Список команд — дублирует смысл /start, но подробнее."""
    await message.answer(
        "<b>Справка</b>\n\n"
        "<code>/start</code> — приветствие\n"
        "<code>/help</code> — эта справка\n"
        "<code>/tasks</code> — список активных задач\n"
        "<code>/done</code> <i>номер</i> — отметить выполненной\n\n"
        "Любой <b>обычный текст</b> (не команда) — новая задача.\n"
        "<b>Голос</b> или <b>аудиофайл</b> — распознавание речи и новая задача."
    )


@router.message(Command("tasks"))
async def cmd_tasks(message: Message, settings: Settings) -> None:
    """Показывает только открытые задачи текущего чата; даты короткие, текст задач экранирован."""
    rows = list_open_tasks(settings.db_path, message.chat.id)
    if not rows:
        await message.answer("📭 <b>Активных задач нет.</b>\n<i>Напишите или надиктуйте первую.</i>")
        return
    parts: list[str] = [
        f"📋 <b>Активные задачи</b> · <i>{len(rows)} шт.</i>",
        "",
    ]
    for r in rows:
        when = format_short_datetime(r.created_at)
        parts.append(f"<b>#{r.id}</b> <i>{when}</i>")
        parts.append(h(r.text))
        parts.append("")
    await message.answer("\n".join(parts).rstrip())


@router.message(Command("done"))
async def cmd_done(message: Message, settings: Settings) -> None:
    """Парсим аргумент вручную из message.text (проще для джуна, чем CommandObject)."""
    parts = (message.text or "").split()
    if len(parts) < 2:
        await message.answer(
            "Укажите номер задачи, например:\n<code>/done 3</code>"
        )
        return
    try:
        task_id = int(parts[1])
    except ValueError:
        await message.answer("Номер должен быть числом, например:\n<code>/done 3</code>")
        return
    if complete_task(settings.db_path, message.chat.id, task_id):
        await message.answer(
            f"✅ <b>Готово</b>\nЗадача <code>#{task_id}</code> отмечена выполненной."
        )
    else:
        await message.answer(
            f"⚠️ Задача <code>#{task_id}</code> не найдена среди активных\n"
            "или уже закрыта. Смотрите список: <code>/tasks</code>"
        )


def _is_audio_document(message: Message) -> bool:
    """Документ с MIME audio/* — не путать с картинкой или zip."""
    doc = message.document
    if not doc or not doc.mime_type:
        return False
    return doc.mime_type.startswith("audio/")


class AudioDocumentFilter(BaseFilter):
    """
    Кастомный фильтр для aiogram: голос приходит как Voice, а «файлом» — как Document.
    F.document + эта проверка отсекают PDF и прочее.
    """

    async def __call__(self, message: Message) -> bool:
        return bool(message.document) and _is_audio_document(message)


async def _transcribe_downloaded(
    message: Message,
    bot: Bot,
    settings: Settings,
    path: str,
) -> None:
    """Общая логика после того как аудио уже лежит на диске по пути path."""
    try:
        text = await transcribe_file(
            path,
            settings.whisper_model,
            settings.whisper_language,
        )
    except Exception:
        logger.exception("transcription failed")
        await message.answer(
            "⚠️ <b>Не получилось распознать</b>\n"
            "<i>Попробуйте другой файл или чуть позже.</i>"
        )
        return
    if not text:
        await message.answer(
            "⚠️ <b>Пустой результат</b>\n"
            "<i>Речь не распознана — запишите громче и короче.</i>"
        )
        return
    tid = add_task(settings.db_path, message.chat.id, text)
    await message.answer(
        "🎤 <b>Задача из голоса</b> · "
        f"<code>#{tid}</code>\n"
        f"<blockquote>{h(text)}</blockquote>\n"
        f"<i>Закрыть:</i> <code>/done {tid}</code>"
    )


async def _voice_or_audio_impl(message: Message, bot: Bot, settings: Settings, suffix: str) -> None:
    """
    Скачивает voice или audio/document во временный файл с расширением suffix,
    затем зовёт распознавание. Файл в finally удаляем — иначе мусор на диске.
    """
    if message.voice:
        if (
            message.voice.duration
            and message.voice.duration > settings.max_voice_seconds
        ):
            await message.answer(
                f"⏱ <b>Слишком длинно</b> (>{settings.max_voice_seconds} с)\n"
                "<i>Запишите короче или разбейте на части.</i>"
            )
            return
        file_obj = message.voice
    elif message.document and _is_audio_document(message):
        file_obj = message.document
    else:
        return

    fd, path = tempfile.mkstemp(suffix=suffix)
    os.close(fd)
    try:
        await bot.download(file_obj, destination=path)
        await _transcribe_downloaded(message, bot, settings, path)
    except Exception:
        logger.exception("download or transcribe pipeline failed")
        await message.answer(
            "⚠️ <b>Файл не обработан</b>\n"
            "<i>Не удалось скачать или открыть аудио.</i>"
        )
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


@router.message(F.voice)
async def on_voice(message: Message, bot: Bot, settings: Settings) -> None:
    """Голосовое в Telegram обычно в контейнере ogg/opus — расширение подсказывает downstream."""
    await _voice_or_audio_impl(message, bot, settings, ".ogg")


@router.message(F.document, AudioDocumentFilter())
async def on_audio_doc(message: Message, bot: Bot, settings: Settings) -> None:
    """Пользователь прислал аудио как файл — берём расширение из имени или .audio."""
    name = message.document.file_name or ""
    ext = os.path.splitext(name)[1] or ".audio"
    await _voice_or_audio_impl(message, bot, settings, ext)


@router.message(F.text & ~F.text.startswith("/"))
async def on_plain_text(message: Message, settings: Settings) -> None:
    """Всё, что не начинается с /, считаем текстом новой задачи (команды отсечены фильтром)."""
    text = (message.text or "").strip()
    if not text:
        return
    tid = add_task(settings.db_path, message.chat.id, text)
    await message.answer(
        f"✅ <b>Задача добавлена</b> · <code>#{tid}</code>\n"
        f"<blockquote>{h(text)}</blockquote>\n"
        f"<i>Закрыть:</i> <code>/done {tid}</code>"
    )


@router.message(F.text.startswith("/"))
async def on_unknown_command(message: Message) -> None:
    """Сюда попадёт /foo, но не /start: у зарегистрированных команд приоритет выше."""
    await message.answer(
        "❔ <b>Неизвестная команда</b>\n"
        "Список команд: <code>/help</code>"
    )
