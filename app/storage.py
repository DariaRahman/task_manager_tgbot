"""
Слой доступа к данным: SQLite, таблица задач.

Здесь только синхронные функции — их вызывают из async-хендлеров aiogram
(для такого объёма БД это нормально; тяжёлое распознавание речи вынесено в to_thread).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class TaskRow:
    """Одна строка из SELECT для списка задач (без поля done — в выборке только открытые)."""

    id: int
    text: str
    created_at: str


def _connect(db_path: str) -> sqlite3.Connection:
    """Открывает файл БД; при необходимости создаёт каталог (если путь вида data/tasks.db)."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    # False: иначе SQLite ругается, если соединение использовать из другого потока (у нас простая схема без конкуренции).
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # доступ к колонкам по имени: row["id"]
    return conn


def init_db(db_path: str) -> None:
    """Создаёт таблицу и индекс, если их ещё нет. Безопасно вызывать при каждом старте бота."""
    conn = _connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                created_at TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        # Ускоряет выборку «все открытые задачи чата» — фильтр по chat_id и done.
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_tasks_chat_done ON tasks (chat_id, done)"
        )
        conn.commit()
    finally:
        conn.close()


def add_task(db_path: str, chat_id: int, text: str) -> int:
    """Вставляет задачу; возвращает id новой строки (нужен для ответа пользователю и /done)."""
    created = datetime.now(timezone.utc).isoformat()
    conn = _connect(db_path)
    try:
        cur = conn.execute(
            "INSERT INTO tasks (chat_id, text, created_at, done) VALUES (?, ?, ?, 0)",
            (chat_id, text, created),
        )
        conn.commit()
        return int(cur.lastrowid)
    finally:
        conn.close()


def list_open_tasks(db_path: str, chat_id: int) -> list[TaskRow]:
    """Все невыполненные задачи одного Telegram-чата, по возрастанию id."""
    conn = _connect(db_path)
    try:
        rows = conn.execute(
            """
            SELECT id, text, created_at
            FROM tasks
            WHERE chat_id = ? AND done = 0
            ORDER BY id ASC
            """,
            (chat_id,),
        ).fetchall()
        return [TaskRow(id=int(r["id"]), text=str(r["text"]), created_at=str(r["created_at"])) for r in rows]
    finally:
        conn.close()


def complete_task(db_path: str, chat_id: int, task_id: int) -> bool:
    """
    Помечает задачу выполненной только если она принадлежит этому chat_id и ещё не done.
    Возвращает True, если строка реально обновилась (удобно отличить «нет такой задачи»).
    """
    conn = _connect(db_path)
    try:
        cur = conn.execute(
            "UPDATE tasks SET done = 1 WHERE id = ? AND chat_id = ? AND done = 0",
            (task_id, chat_id),
        )
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()
