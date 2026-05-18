"""
aiogram FSM state groups used across the bot.
"""

from aiogram.fsm.state import State, StatesGroup


class SetupStates(StatesGroup):
    """States for the /setup registration wizard (group chat phase)."""
    waiting_for_participants = State()


class TaskCreationStates(StatesGroup):
    """States for the DM-based task creation wizard."""
    waiting_for_task_name = State()
    waiting_for_last_performer = State()
    waiting_for_balance = State()
    waiting_for_custom_balance = State()
    waiting_for_add_more = State()
