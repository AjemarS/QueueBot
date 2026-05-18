"""
Configuration — reads BOT_TOKEN from environment variables.
Create a .env file or export BOT_TOKEN before running.
"""

import os

BOT_TOKEN: str = os.environ.get("BOT_TOKEN", "")
if not BOT_TOKEN:
    raise EnvironmentError(
        "BOT_TOKEN is not set. "
        "Export it as an environment variable or add it to a .env file."
    )

DATABASE_PATH: str = os.environ.get("DATABASE_PATH", "queue_bot.db")
