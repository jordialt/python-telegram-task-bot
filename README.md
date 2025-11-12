# 🤖 Python & Docker Task Bot for Telegram

A fully-featured Telegram bot for managing a personal to-do list. It's conversational, pro-active, and 100% dockerised.

## 🚀 Core Features

* **Full CRUD:** Add, edit, complete, and delete tasks.
* **Conversational:** Uses `ConversationHandler` to guide users through adding tasks in multiple steps (description + due date).
* **Smart Date Parsing:** Uses `dateparser` to understand natural language dates like "tomorrow" or "next Monday".
* **Pro-active Reminders:** Uses `JobQueue` to send a daily morning reminder for any tasks due that day.
* **Interactive Buttons:** Employs `InlineKeyboardMarkup` for fast, easy management (completing, editing, deleting).
* **Multi-User:** Each user has their own private, separate task list.
* **Persistent:** The SQLite database is stored in a named Docker volume to ensure no data is lost on restart.

## 🛠️ Tech Stack

* **Language:** Python 3.10
* **Bot Library:** `python-telegram-bot` (v22.x)
* **Database:** SQLite 3
* **Containerisation:** Docker & Docker Compose
* **Key Libraries:** `pytz` (timezones), `dateparser`, `python-dotenv`.

## ⚙️ How to Run Locally

1.  Clone this repository:
    ```bash
    git clone [https://github.com/jordialt/python-telegram-task-bot.git](https://github.com/jordialt/python-telegram-task-bot.git)
    cd python-telegram-task-bot
    ```
2.  Create your `.env` secrets file. You can copy the example file if you've created one:
    ```bash
    # e.g., cp .env.example .env
    # Then, edit .env and add your TELEGRAM_TOKEN
    ```
3.  Build and run the Docker container:
    ```bash
    docker compose up --build -d
    ```
4.  Talk to your bot on Telegram!