<<<<<<< HEAD
# QueueBot
=======
# Anti-Spam Balance-Based Queue Bot

A Telegram bot for managing a fair-turn task queue between exactly two users in a group chat.  
Single pinned message, zero chat spam, mathematical balance tracking.

## File Structure

```
queue_bot/
├── bot.py           — Entry point, polling setup
├── config.py        — BOT_TOKEN + DATABASE_PATH from env vars
├── database.py      — aiosqlite schema, init, CRUD helpers
├── states.py        — aiogram FSM state groups
├── filters.py       — IsGroupFilter / IsPrivateFilter
├── keyboards.py     — All InlineKeyboardMarkup factories
├── messages.py      — HTML-formatted message text builders
├── queue_logic.py   — Balance/turn logic (pure functions)
├── routers.py       — All Routers and handlers
└── requirements.txt
```

## Setup

```bash
pip install -r requirements.txt
export BOT_TOKEN="your_token_here"
python bot.py
```

## Usage Flow

### Phase 1 — Group Registration
1. Add the bot to your group and give it admin rights (needed to pin messages).
2. Type `/setup` in the group.
3. Two users press **"👤 Я Учасник 1"** and **"👤 Я Учасник 2"**.

### Phase 2 — Task Configuration (Admin DM)
After both slots are filled the bot opens a private chat with the admin to:
- Enter task names (repeatable for multiple tasks).
- Set who did the task last.
- Set any initial balance/debt.
- Click **"✅ Завершити та запустити"** to deploy the panel.

> **Note:** The admin must have started the bot in private (`/start`) at least once before, otherwise Telegram blocks the DM.

### Phase 3 — Daily Use (Group)
- The bot sends and **pins** one control panel message.
- Tap a task → see whose turn it is and the current balance.
- Tap **"✅ Я виконав(ла) завдання"** → balance updates, panel refreshes.
- No new messages are ever sent to the group.

## Balance Logic

| State | Whose Turn |
|---|---|
| `balance > 0` | User B (owes turns) |
| `balance < 0` | User A (owes turns) |
| `balance == 0`, last was A | User B |
| `balance == 0`, last was B | User A |
| `balance == 0`, nobody yet | Anyone |

User A completing a task → `balance += 1`  
User B completing a task → `balance -= 1`
>>>>>>> 46f69d0 (Basic version)
