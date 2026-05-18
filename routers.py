"""
routers.py — All aiogram Router definitions and handlers.

Contains:
  - setup_router : /setup command + registration wizard (group chat)
                   + task-creation FSM wizard (admin DM)
  - task_router  : main control panel interactions (group chat)
"""

from __future__ import annotations

import logging
from typing import Optional

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import database as db
from filters import IsGroupFilter, IsPrivateFilter
from keyboards import (
    kb_add_more,
    kb_initial_balance,
    kb_last_performer,
    kb_registration,
    kb_task_list,
    kb_task_view,
)
from messages import (
    text_registration_complete,
    text_registration_partial,
    text_registration_start,
    text_task_list_panel,
    text_task_view,
)
from queue_logic import build_done_feedback
from states import SetupStates, TaskCreationStates

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

setup_router = Router(name="setup")
task_router = Router(name="tasks")


# ===========================================================================
# Helpers
# ===========================================================================

async def _safe_edit(
    bot: Bot,
    chat_id: int,
    message_id: int,
    text: str,
    reply_markup=None,
) -> None:
    """Edit a message, ignoring 'message is not modified' errors."""
    try:
        await bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc):
            raise


async def _render_task_list(bot: Bot, config: dict) -> None:
    """Re-render the main panel to the task-list view."""
    tasks = await db.get_tasks(config["chat_id"])
    await _safe_edit(
        bot,
        config["chat_id"],
        config["main_message_id"],
        text_task_list_panel(tasks, config),
        reply_markup=kb_task_list(tasks),
    )


async def _render_task_view(bot: Bot, config: dict, task: dict) -> None:
    """Re-render the main panel to a single task view."""
    tasks = await db.get_tasks(config["chat_id"])
    task_index = next(
        (i for i, t in enumerate(tasks) if t["task_id"] == task["task_id"]), 0
    )
    await _safe_edit(
        bot,
        config["chat_id"],
        config["main_message_id"],
        text_task_view(task, config, task_index),
        reply_markup=kb_task_view(task["task_id"]),
    )


# ===========================================================================
# /reset command (group chat)
# ===========================================================================

@setup_router.message(Command("reset"), IsGroupFilter())
async def cmd_reset(message: Message) -> None:
    """Wipe all data for this chat. Only registered participants may call this."""
    chat_id = message.chat.id
    config = await db.get_group_config(chat_id)

    if not config or message.from_user.id not in (
        config.get("user_a_id"),
        config.get("user_b_id"),
    ):
        await message.answer("⛔ Тільки учасники черги можуть скинути налаштування.")
        return

    await db.reset_chat(chat_id)
    await message.answer(
        "🗑️ Усі дані цього чату скинуто.\n"
        "Запустіть /setup щоб налаштувати бота знову."
    )


# ===========================================================================
# Phase 1 — /setup command (group chat)
# ===========================================================================

@setup_router.message(Command("setup"), IsGroupFilter())
async def cmd_setup(message: Message, state: FSMContext) -> None:
    """Admin triggers /setup in the group."""
    chat_id = message.chat.id
    admin_id = message.from_user.id

    await db.upsert_group_config(chat_id)

    sent = await message.answer(
        text_registration_start(),
        reply_markup=kb_registration(),
    )

    # Persist wizard meta in DB so ANY user's callback can read it —
    # not just the admin whose FSM state is set.
    await db.set_wizard_meta(chat_id, admin_id, sent.message_id)

    # Keep FSM state on the admin only to track "setup in progress"
    await state.update_data(chat_id=chat_id)
    await state.set_state(SetupStates.waiting_for_participants)


# ---------------------------------------------------------------------------
# Registration button callbacks (group chat)
#
# KEY FIX: No FSM state filter here.
# The state is stored per-user, so the second participant's state is None
# and would never match SetupStates.waiting_for_participants.
# Instead we validate via the DB: wizard_message_id must exist (setup is
# in progress) and both slots must not be already filled.
# ---------------------------------------------------------------------------

@setup_router.callback_query(
    F.data.in_({"register:a", "register:b"}),
    IsGroupFilter(),
)
async def cb_register_participant(callback: CallbackQuery, bot: Bot) -> None:
    chat_id = callback.message.chat.id
    config = await db.get_group_config(chat_id)

    # Guard: setup must have been started
    if not config or not config.get("wizard_message_id"):
        await callback.answer("Спочатку запустіть /setup.", show_alert=False)
        return

    wizard_msg_id: int = config["wizard_message_id"]
    admin_id: int = config["admin_id"]
    clicker_id: int = callback.from_user.id
    clicker_name: str = callback.from_user.first_name
    slot: str = callback.data.split(":")[1]  # "a" or "b"

    # Prevent stealing an already-taken slot or cross-slot double registration
    if slot == "a":
        if config.get("user_b_id") == clicker_id:
            await callback.answer("Ти вже зареєстрований як Учасник 2!", show_alert=False)
            return
        if config.get("user_a_id") and config["user_a_id"] != clicker_id:
            await callback.answer("Учасник 1 вже зареєстрований!", show_alert=False)
            return
        await db.set_user_a(chat_id, clicker_id, clicker_name)
    else:
        if config.get("user_a_id") == clicker_id:
            await callback.answer("Ти вже зареєстрований як Учасник 1!", show_alert=False)
            return
        if config.get("user_b_id") and config["user_b_id"] != clicker_id:
            await callback.answer("Учасник 2 вже зареєстрований!", show_alert=False)
            return
        await db.set_user_b(chat_id, clicker_id, clicker_name)

    await callback.answer("Зареєстровано! ✅", show_alert=False)

    # Refresh config and update wizard message
    config = await db.get_group_config(chat_id)
    user_a_name: Optional[str] = config.get("user_a_name")
    user_b_name: Optional[str] = config.get("user_b_name")

    if user_a_name and user_b_name:
        # Both slots filled → show completion, then open admin DM
        await _safe_edit(
            bot,
            chat_id,
            wizard_msg_id,
            text_registration_complete(user_a_name, user_b_name),
            reply_markup=None,
        )

        # Open private chat with the admin to start task creation
        # Register BEFORE sending so the handler is ready the moment admin replies
        _pending_setups[admin_id] = chat_id
        try:
            await bot.send_message(
                admin_id,
                f"👋 Чудово! <b>{user_a_name}</b> та <b>{user_b_name}</b> зареєстровані.\n\n"
                "Тепер додамо завдань.\n\n"
                "📝 <b>Введіть назву для першого завдання</b> "
                "(наприклад: <i>Миття посуду</i>):",
            )
        except TelegramBadRequest:
            await bot.send_message(
                chat_id,
                "⚠️ Не вдалося відкрити ЛС з адміністратором. "
                "Переконайтеся, що ви спочатку написали боту у ЛС.",
            )
    else:
        await _safe_edit(
            bot,
            chat_id,
            wizard_msg_id,
            text_registration_partial(user_a_name, user_b_name),
            reply_markup=kb_registration(
                user_a_taken=bool(user_a_name),
                user_b_taken=bool(user_b_name),
            ),
        )


# ===========================================================================
# Phase 2 — Task creation FSM (admin's private chat / DM)
# ===========================================================================

# Lightweight in-memory pending-setup tracker (admin_id → group chat_id)
_pending_setups: dict[int, int] = {}


@setup_router.message(IsPrivateFilter(), F.text)
async def dm_text_handler(message: Message, state: FSMContext) -> None:
    """
    Catch-all text handler in DM.
    Handles:
      - Task name input  (TaskCreationStates.waiting_for_task_name)
      - Custom balance   (TaskCreationStates.waiting_for_custom_balance)
      - First arrival from registration (no state → start wizard automatically)
    """
    current_state = await state.get_state()
    user_id = message.from_user.id

    # ── No active FSM state: check if admin arrived from group setup ──
    if current_state is None:
        if user_id not in _pending_setups:
            return  # unknown user in DM, ignore
        chat_id = _pending_setups[user_id]
        config = await db.get_group_config(chat_id)
        await state.update_data(
            group_chat_id=chat_id,
            user_a_name=config["user_a_name"],
            user_b_name=config["user_b_name"],
            user_a_id=config["user_a_id"],
            user_b_id=config["user_b_id"],
        )
        await state.set_state(TaskCreationStates.waiting_for_task_name)
        # Do NOT return — fall through so the text the admin just typed
        # is processed immediately as the task name instead of being dropped.
        current_state = TaskCreationStates.waiting_for_task_name


    # ── Waiting for task name ──
    if current_state == TaskCreationStates.waiting_for_task_name:
        task_name = message.text.strip()
        if not task_name:
            await message.answer("❌ Назва не може бути порожньою. Спробуйте ще раз:")
            return

        data = await state.get_data()
        await state.update_data(task_name=task_name)
        await state.set_state(TaskCreationStates.waiting_for_last_performer)

        await message.answer(
            f"👤 Хто виконував завдання <b>«{task_name}»</b> останнього разу?",
            reply_markup=kb_last_performer(data["user_a_name"], data["user_b_name"]),
        )
        return

    # ── Waiting for custom balance integer ──
    if current_state == TaskCreationStates.waiting_for_custom_balance:
        try:
            value = int(message.text.strip())
        except ValueError:
            await message.answer("❌ Будь ласка, введіть ціле число (наприклад: 3 або -2):")
            return

        await _save_task_and_prompt_next(message, state, custom_balance=value)
        return


@setup_router.callback_query(
    TaskCreationStates.waiting_for_last_performer,
    F.data.in_({"last:a", "last:b", "last:none"}),
    IsPrivateFilter(),
)
async def cb_last_performer(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    user_a_name: str = data["user_a_name"]
    user_a_id: int = data["user_a_id"]
    user_b_name: str = data["user_b_name"]
    user_b_id: int = data["user_b_id"]

    choice = callback.data.split(":")[1]
    if choice == "a":
        last_user_id: Optional[int] = user_a_id
        last_name = user_a_name
    elif choice == "b":
        last_user_id = user_b_id
        last_name = user_b_name
    else:
        last_user_id = None
        last_name = "Ніхто"

    await state.update_data(last_user_id=last_user_id)
    await state.set_state(TaskCreationStates.waiting_for_balance)
    await callback.answer()

    await callback.message.edit_text(
        f"⚖️ Чи є стартовий борг по завданню "
        f"<b>«{data['task_name']}»</b>?\n\n"
        f"🕒 Останнім виконував: <b>{last_name}</b>",
        reply_markup=kb_initial_balance(user_a_name, user_b_name),
    )


@setup_router.callback_query(
    TaskCreationStates.waiting_for_balance,
    F.data.in_({"debt:a", "debt:zero", "debt:b", "debt:custom"}),
    IsPrivateFilter(),
)
async def cb_initial_balance(callback: CallbackQuery, state: FSMContext) -> None:
    choice = callback.data.split(":")[1]
    await callback.answer()

    if choice == "custom":
        await state.set_state(TaskCreationStates.waiting_for_custom_balance)
        await callback.message.edit_text(
            "🔢 Введіть початковий баланс як ціле число.\n\n"
            "<i>Позитивне число → User B винен User A.\n"
            "Негативне число → User A винен User B.</i>"
        )
        return

    balance_map = {"a": -1, "zero": 0, "b": 1}
    balance = balance_map[choice]
    await _save_task_and_prompt_next(callback.message, state, custom_balance=balance)


async def _save_task_and_prompt_next(
    message: Message,
    state: FSMContext,
    custom_balance: int,
) -> None:
    """Persist the task to DB and ask whether to add another."""
    data = await state.get_data()
    chat_id: int = data["group_chat_id"]
    task_name: str = data["task_name"]
    last_user_id: Optional[int] = data.get("last_user_id")

    task_id = await db.create_task(chat_id, task_name, custom_balance, last_user_id)
    logger.info("Task created: id=%d name=%r chat_id=%d", task_id, task_name, chat_id)

    await state.set_state(TaskCreationStates.waiting_for_add_more)
    await message.answer(
        f"✅ Завдання <b>«{task_name}»</b> створено!\n\n"
        "Бажаєте додати ще одне завдання?",
        reply_markup=kb_add_more(),
    )


@setup_router.callback_query(
    TaskCreationStates.waiting_for_add_more,
    F.data.in_({"wizard:add_more", "wizard:finish"}),
    IsPrivateFilter(),
)
async def cb_add_more_or_finish(callback: CallbackQuery, state: FSMContext, bot: Bot) -> None:
    await callback.answer()

    if callback.data == "wizard:add_more":
        await state.set_state(TaskCreationStates.waiting_for_task_name)
        await callback.message.edit_text(
            "📝 <b>Введіть назву для наступного завдання:</b>"
        )
        return

    # ── Finish: deploy the control panel into the group ──
    data = await state.get_data()
    chat_id: int = data["group_chat_id"]
    await state.clear()

    tasks = await db.get_tasks(chat_id)
    if not tasks:
        await callback.message.edit_text(
            "⚠️ Жодного завдання не додано. "
            "Поверніться до групи і введіть /setup знову."
        )
        return

    config = await db.get_group_config(chat_id)
    if not config:
        await callback.message.edit_text(
            "⚠️ Черга не налаштована. "
            "Поверніться до групи і введіть /setup знову."
        )
        return

    sent = await bot.send_message(
        chat_id,
        text_task_list_panel(tasks, config),
        reply_markup=kb_task_list(tasks),
    )

    # Pin the control panel message
    try:
        await bot.pin_chat_message(chat_id, sent.message_id, disable_notification=True)
    except TelegramBadRequest as exc:
        logger.warning("Could not pin message: %s", exc)

    await db.set_main_message_id(chat_id, sent.message_id)

    await callback.message.edit_text(
        "🚀 <b>Панель керування запущена!</b>\n\n"
        "Поверніться до групи — повідомлення закріплено."
    )


# ===========================================================================
# Phase 3 — Main control panel (group chat)
# ===========================================================================

async def _verify_participant(callback: CallbackQuery, config: dict) -> bool:
    """Return True if the clicker is a registered participant; answer alert if not."""
    uid = callback.from_user.id
    if uid not in (config["user_a_id"], config["user_b_id"]):
        await callback.answer("Ви не є учасником цієї черги!", show_alert=False)
        return False
    return True


@task_router.callback_query(F.data == "task:back", IsGroupFilter())
async def cb_back_to_list(callback: CallbackQuery, bot: Bot) -> None:
    config = await db.get_group_config(callback.message.chat.id)
    if not config:
        await callback.answer("Бот ще не налаштовано.", show_alert=False)
        return
    if not await _verify_participant(callback, config):
        return

    await callback.answer()
    await _render_task_list(bot, config)


@task_router.callback_query(F.data.startswith("task:select:"), IsGroupFilter())
async def cb_select_task(callback: CallbackQuery, bot: Bot) -> None:
    chat_id = callback.message.chat.id
    config = await db.get_group_config(chat_id)
    if not config:
        await callback.answer("Бот ще не налаштовано.", show_alert=False)
        return
    if not await _verify_participant(callback, config):
        return

    task_id = int(callback.data.split(":")[2])
    task = await db.get_task(task_id)
    if not task:
        await callback.answer("Завдання не знайдено.", show_alert=False)
        return

    await callback.answer()
    await _render_task_view(bot, config, task)


@task_router.callback_query(F.data.startswith("task:done:"), IsGroupFilter())
async def cb_task_done(callback: CallbackQuery, bot: Bot) -> None:
    chat_id = callback.message.chat.id
    config = await db.get_group_config(chat_id)
    if not config:
        await callback.answer("Бот ще не налаштовано.", show_alert=False)
        return
    if not await _verify_participant(callback, config):
        return

    task_id = int(callback.data.split(":")[2])
    task = await db.get_task(task_id)
    if not task:
        await callback.answer("Завдання не знайдено.", show_alert=False)
        return

    clicker_id = callback.from_user.id
    old_balance: int = task["balance"]

    # Update balance: A done → +1, B done → -1
    new_balance = old_balance + 1 if clicker_id == config["user_a_id"] else old_balance - 1
    await db.update_task_after_done(task_id, new_balance, clicker_id)

    feedback = build_done_feedback(
        callback.from_user.first_name,
        old_balance,
        new_balance,
        config["user_a_id"],
        config["user_b_id"],
        clicker_id,
    )
    await callback.answer(feedback, show_alert=False)

    updated_task = await db.get_task(task_id)
    await _render_task_view(bot, config, updated_task)