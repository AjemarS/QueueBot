"""
Message text builders — centralised HTML-formatted strings for the bot UI.
"""

from __future__ import annotations

from typing import Optional

from queue_logic import (
    balance_status_text,
    determine_turn,
    last_performer_text,
)

TASK_EMOJIS = ["🧺", "🧹", "🍽️", "🛒", "🐾", "🌿", "🧼", "🗑️", "💡", "📦"]


def text_registration_start() -> str:
    return (
        "⚙️ <b>Налаштування черги</b>\n\n"
        "Будь ласка, визначте двох учасників, "
        "які будуть виконувати завдання:"
    )


def text_registration_partial(
    user_a_name: Optional[str],
    user_b_name: Optional[str],
) -> str:
    a_line = f"✅ Учасник 1: <b>{user_a_name}</b>" if user_a_name else "⏳ Учасник 1: очікується..."
    b_line = f"✅ Учасник 2: <b>{user_b_name}</b>" if user_b_name else "⏳ Учасник 2: очікується..."
    return (
        "⚙️ <b>Налаштування черги</b>\n\n"
        f"{a_line}\n{b_line}\n\n"
        "Натисніть кнопку, щоб зареєструватися як учасник."
    )


def text_registration_complete(user_a_name: str, user_b_name: str) -> str:
    return (
        "✅ Учасників успішно додано!\n\n"
        f"<b>{user_a_name}</b> 🤝 <b>{user_b_name}</b>\n\n"
        "Переходимо в приватні повідомлення з адміністратором "
        "для створення завдань."
    )


def text_task_list_panel(tasks: list[dict], config: dict) -> str:
    """
    Main panel header with a per-task 'whose turn' summary, e.g.:
        📋 Головна панель черг
        Виберіть завдання зі списку нижче, щоб керувати чергою:

        🧺 Миття посуду: Олег
        🧹 Прибирання: Аня
    """
    
    user_a_id: int = config["user_a_id"]
    user_b_id: int = config["user_b_id"]
    user_a_name: str = config["user_a_name"]
    user_b_name: str = config["user_b_name"]

    lines: list[str] = []
    for idx, task in enumerate(tasks):
        emoji = TASK_EMOJIS[idx % len(TASK_EMOJIS)]
        turn = determine_turn(
            task["balance"],
            task["last_user_id"],
            user_a_id,
            user_b_id,
            user_a_name,
            user_b_name,
        )
        lines.append(f"{emoji} {task['task_name']}: <b>{turn}</b>")

    summary = "\n".join(lines)
    return (
        "📋 <b>Головна панель черг</b>\n"
        "Виберіть завдання зі списку нижче, щоб керувати чергою:\n\n"
        f"{summary}"
    )


def text_task_view(
    task: dict,
    config: dict,
    task_index: int = 0,
) -> str:
    emoji = TASK_EMOJIS[task_index % len(TASK_EMOJIS)]
    balance: int = task["balance"]
    last_uid: Optional[int] = task["last_user_id"]

    user_a_id: int = config["user_a_id"]
    user_b_id: int = config["user_b_id"]
    user_a_name: str = config["user_a_name"]
    user_b_name: str = config["user_b_name"]

    turn = determine_turn(balance, last_uid, user_a_id, user_b_id, user_a_name, user_b_name)
    status = balance_status_text(balance, user_a_name, user_b_name)
    last_name = last_performer_text(last_uid, user_a_id, user_a_name, user_b_id, user_b_name)

    return (
        f"{emoji} <b>Завдання: {task['task_name']}</b>\n\n"
        f"👤 <b>Поточна черга:</b> {turn}\n"
        f"📊 <b>Стан балансу:</b> {status}\n"
        f"🕒 <b>Останнім виконував:</b> {last_name}"
    )
