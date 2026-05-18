"""
Database layer: schema definition, initialisation, and async CRUD helpers.
All functions use aiosqlite for non-blocking SQLite access.
"""

from __future__ import annotations

import logging
from typing import Optional

import aiosqlite

from config import DATABASE_PATH

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

_DDL = """
CREATE TABLE IF NOT EXISTS GroupConfig (
    chat_id           INTEGER PRIMARY KEY,
    user_a_id         INTEGER NULL,
    user_a_name       TEXT    NULL,
    user_b_id         INTEGER NULL,
    user_b_name       TEXT    NULL,
    main_message_id   INTEGER NULL,
    wizard_message_id INTEGER NULL,
    admin_id          INTEGER NULL
);

CREATE TABLE IF NOT EXISTS Tasks (
    task_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id      INTEGER NOT NULL,
    task_name    TEXT    NOT NULL,
    balance      INTEGER DEFAULT 0,
    last_user_id INTEGER NULL,
    FOREIGN KEY(chat_id) REFERENCES GroupConfig(chat_id)
);
"""


async def init_db() -> None:
    """Create tables if they do not exist."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.executescript(_DDL)
        # Migrate existing DB: add columns if they are missing
        for col, definition in [
            ("wizard_message_id", "INTEGER NULL"),
            ("admin_id", "INTEGER NULL"),
        ]:
            try:
                await db.execute(
                    f"ALTER TABLE GroupConfig ADD COLUMN {col} {definition}"
                )
                await db.commit()
                logger.info("Migrated: added column GroupConfig.%s", col)
            except Exception:
                pass  # column already exists
    logger.info("Database initialised at %s", DATABASE_PATH)


# ---------------------------------------------------------------------------
# GroupConfig helpers
# ---------------------------------------------------------------------------

async def get_group_config(chat_id: int) -> Optional[dict]:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM GroupConfig WHERE chat_id = ?", (chat_id,)
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def upsert_group_config(chat_id: int) -> None:
    """Ensure a GroupConfig row exists for this chat."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO GroupConfig (chat_id) VALUES (?)",
            (chat_id,),
        )
        await db.commit()


async def set_wizard_meta(
    chat_id: int, admin_id: int, wizard_message_id: int
) -> None:
    """Persist the registration wizard message id and the initiating admin."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "UPDATE GroupConfig "
            "SET admin_id = ?, wizard_message_id = ? "
            "WHERE chat_id = ?",
            (admin_id, wizard_message_id, chat_id),
        )
        await db.commit()


async def set_user_a(chat_id: int, user_id: int, user_name: str) -> None:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "UPDATE GroupConfig SET user_a_id = ?, user_a_name = ? WHERE chat_id = ?",
            (user_id, user_name, chat_id),
        )
        await db.commit()


async def set_user_b(chat_id: int, user_id: int, user_name: str) -> None:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "UPDATE GroupConfig SET user_b_id = ?, user_b_name = ? WHERE chat_id = ?",
            (user_id, user_name, chat_id),
        )
        await db.commit()


async def set_main_message_id(chat_id: int, message_id: int) -> None:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "UPDATE GroupConfig SET main_message_id = ? WHERE chat_id = ?",
            (message_id, chat_id),
        )
        await db.commit()


# ---------------------------------------------------------------------------
# Task helpers
# ---------------------------------------------------------------------------

async def create_task(
    chat_id: int,
    task_name: str,
    balance: int,
    last_user_id: Optional[int],
) -> int:
    """Insert a new task and return its task_id."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        cur = await db.execute(
            "INSERT INTO Tasks (chat_id, task_name, balance, last_user_id) "
            "VALUES (?, ?, ?, ?)",
            (chat_id, task_name, balance, last_user_id),
        )
        await db.commit()
        return cur.lastrowid  # type: ignore[return-value]


async def get_tasks(chat_id: int) -> list[dict]:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM Tasks WHERE chat_id = ? ORDER BY task_id", (chat_id,)
        ) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]


async def get_task(task_id: int) -> Optional[dict]:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM Tasks WHERE task_id = ?", (task_id,)
        ) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def update_task_after_done(
    task_id: int, new_balance: int, last_user_id: int
) -> None:
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute(
            "UPDATE Tasks SET balance = ?, last_user_id = ? WHERE task_id = ?",
            (new_balance, last_user_id, task_id),
        )
        await db.commit()


# ---------------------------------------------------------------------------
# Reset helper
# ---------------------------------------------------------------------------

async def reset_chat(chat_id: int) -> None:
    """Delete all tasks and group config for the given chat."""
    async with aiosqlite.connect(DATABASE_PATH) as db:
        await db.execute("DELETE FROM Tasks WHERE chat_id = ?", (chat_id,))
        await db.execute("DELETE FROM GroupConfig WHERE chat_id = ?", (chat_id,))
        await db.commit()
    logger.info("Chat %d data reset.", chat_id)