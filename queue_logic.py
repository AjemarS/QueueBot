"""
Business logic: balance calculation, turn determination, and UI text rendering.
Pure functions — no I/O side-effects.
"""

from __future__ import annotations

from typing import Optional


# ---------------------------------------------------------------------------
# Turn determination
# ---------------------------------------------------------------------------

def determine_turn(
    balance: int,
    last_user_id: Optional[int],
    user_a_id: int,
    user_b_id: int,
    user_a_name: str,
    user_b_name: str,
) -> str:
    """Return the display name of the user whose turn it is."""
    if balance > 0:
        return user_b_name          # B must work to bring balance back to 0
    if balance < 0:
        return user_a_name          # A must work to bring balance back to 0
    # balance == 0
    if last_user_id == user_a_id:
        return user_b_name
    if last_user_id == user_b_id:
        return user_a_name
    return "Будь-хто (перший клік починає чергу)"


# ---------------------------------------------------------------------------
# Callback feedback message
# ---------------------------------------------------------------------------

def build_done_feedback(
    clicker_name: str,
    old_balance: int,
    new_balance: int,
    user_a_id: int,
    user_b_id: int,
    clicker_id: int,
) -> str:
    """Human-readable feedback shown as a pop-up after clicking Done."""
    if clicker_id == user_a_id:
        # A did the task → balance += 1
        if old_balance < 0:
            return f"✅ {clicker_name}, ти зменшив(ла) свій борг!"
        if old_balance == 0:
            return f"✅ {clicker_name}, ти взяв(ла) завдання авансом!"
        return f"✅ {clicker_name}, ти збільшив(ла) перевагу!"
    else:
        # B did the task → balance -= 1
        if old_balance > 0:
            return f"✅ {clicker_name}, ти зменшив(ла) свій борг!"
        if old_balance == 0:
            return f"✅ {clicker_name}, ти взяв(ла) завдання авансом!"
        return f"✅ {clicker_name}, ти збільшив(ла) перевагу!"


# ---------------------------------------------------------------------------
# Balance status text
# ---------------------------------------------------------------------------

def balance_status_text(
    balance: int,
    user_a_name: str,
    user_b_name: str,
) -> str:
    if balance == 0:
        return "Баланс рівний ⚖️"
    if balance > 0:
        return f"{user_b_name} повинен(на) виконати ще <b>{balance}</b> раз(и)"
    return f"{user_a_name} повинен(на) виконати ще <b>{abs(balance)}</b> раз(и)"


# ---------------------------------------------------------------------------
# Last-performer text
# ---------------------------------------------------------------------------

def last_performer_text(
    last_user_id: Optional[int],
    user_a_id: int,
    user_a_name: str,
    user_b_id: int,
    user_b_name: str,
) -> str:
    if last_user_id == user_a_id:
        return user_a_name
    if last_user_id == user_b_id:
        return user_b_name
    return "Ніхто"
