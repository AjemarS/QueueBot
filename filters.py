"""
Custom aiogram filters.
"""

from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import Message, CallbackQuery


class IsGroupFilter(BaseFilter):
    """Passes only in group/supergroup chats."""

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        chat = event.chat if isinstance(event, Message) else event.message.chat
        return chat.type in ("group", "supergroup")


class IsPrivateFilter(BaseFilter):
    """Passes only in private chats."""

    async def __call__(self, event: Message | CallbackQuery) -> bool:
        chat = event.chat if isinstance(event, Message) else event.message.chat
        return chat.type == "private"
