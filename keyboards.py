"""
Keyboard builder helpers — all InlineKeyboardMarkup factories live here.
"""

from __future__ import annotations

from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder


# ---------------------------------------------------------------------------
# Phase 1 — Registration wizard (group)
# ---------------------------------------------------------------------------

def kb_registration(user_a_taken: bool = False, user_b_taken: bool = False) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="👤 Я Учасник 1" + (" ✅" if user_a_taken else ""),
        callback_data="register:a",
    )
    builder.button(
        text="👤 Я Учасник 2" + (" ✅" if user_b_taken else ""),
        callback_data="register:b",
    )
    builder.adjust(2)
    return builder.as_markup()


# ---------------------------------------------------------------------------
# Phase 2 — Task creation DM wizard
# ---------------------------------------------------------------------------

def kb_last_performer(user_a_name: str, user_b_name: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=user_a_name, callback_data="last:a")
    builder.button(text=user_b_name, callback_data="last:b")
    builder.button(text="Ніхто / Почати з нуля", callback_data="last:none")
    builder.adjust(2, 1)
    return builder.as_markup()


def kb_initial_balance(user_a_name: str, user_b_name: str) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text=f"{user_a_name} винен 1 раз", callback_data="debt:a")
    builder.button(text="Нарівні (0)", callback_data="debt:zero")
    builder.button(text=f"{user_b_name} винен 1 раз", callback_data="debt:b")
    builder.button(text="Ввести інше число", callback_data="debt:custom")
    builder.adjust(3, 1)
    return builder.as_markup()


def kb_add_more() -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="➕ Додати ще одне", callback_data="wizard:add_more")
    builder.button(text="✅ Завершити та запустити", callback_data="wizard:finish")
    builder.adjust(1)
    return builder.as_markup()


# ---------------------------------------------------------------------------
# Phase 3 — Main control panel (group)
# ---------------------------------------------------------------------------

def kb_task_list(tasks: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    task_emojis = ["🧺", "🧹", "🍽️", "🛒", "🐾", "🌿", "🧼", "🗑️", "💡", "📦"]
    for idx, task in enumerate(tasks):
        emoji = task_emojis[idx % len(task_emojis)]
        builder.button(
            text=f"{emoji} {task['task_name']}",
            callback_data=f"task:select:{task['task_id']}",
        )
    builder.adjust(1)
    return builder.as_markup()


def kb_task_view(task_id: int) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="✅ Я виконав(ла) завдання", callback_data=f"task:done:{task_id}")
    builder.button(text="🔙 Назад до списку завдань", callback_data="task:back")
    builder.adjust(1)
    return builder.as_markup()
