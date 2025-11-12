import logging
import datetime
import dateparser
import database
import pytz
import os
from dotenv import load_dotenv
from collections import defaultdict

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.error import Forbidden
from telegram.ext import (
    ApplicationBuilder,
    ContextTypes,
    CommandHandler,
    CallbackQueryHandler,
    ConversationHandler,
    MessageHandler,
    filters
)

load_dotenv()

TIMEZONE = pytz.timezone('Europe/Madrid')

# Define states for our conversation
STATE_DESCRIPTION, STATE_DUE_DATE, STATE_EDIT_DESC, STATE_EDIT_DATE = range(4)

def build_tasks_keyboard(user_id):
    """
    Fetches pending tasks and builds an InlineKeyboardMarkup.
    Now includes the Edit button.
    """
    tasks = database.get_pending_tasks(user_id)
    
    if not tasks:
        return None

    keyboard = []
    for (task_id, description, due_date_str) in tasks:
        
        date_text = ""
        if due_date_str:
            try:
                due_date_obj = datetime.datetime.fromisoformat(due_date_str)
                date_text = f" (🗓️ {due_date_obj.strftime('%d/%m')})"
            except ValueError:
                date_text = " (⚠️ Invalid Date)"

        task_text = f"{description[:20]}{'...' if len(description) > 20 else ''}{date_text}"

        row = [
            InlineKeyboardButton(
                f"✅ {task_text}",
                callback_data=f"complete:{task_id}"
            ),
            InlineKeyboardButton(
                "✏️",
                callback_data=f"edit_menu:{task_id}"
            ),
            InlineKeyboardButton(
                "❌", 
                callback_data=f"delete:{task_id}"
            )
        ]
        keyboard.append(row)
    
    return InlineKeyboardMarkup(keyboard)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Sends a welcome message.
    """
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text="Hello! I'm your task bot.\n"
             "Commands:\n"
             "  /newtask - Add a new task\n"
             "  /listtasks - Show pending tasks\n"
             "  /listcompleted - Show completed tasks\n"
             "  /cancel - Cancel the current operation"
    )

async def list_tasks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Shows pending tasks with interactive buttons.
    """
    user_id = update.effective_user.id
    reply_markup = build_tasks_keyboard(user_id)
    
    if reply_markup:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="Your pending tasks:",
            reply_markup=reply_markup
        )
    else:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="No pending tasks! 🎉"
        )

async def list_completed(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Displays recently completed tasks.
    """
    user_id = update.effective_user.id
    tasks = database.get_completed_tasks(user_id)
    
    if not tasks:
        await context.bot.send_message(
            chat_id=update.effective_chat.id,
            text="You haven't completed any tasks recently."
        )
        return

    message = "Your recently completed tasks:\n"
    for (task_id, description) in tasks:
        message += f"· (ID: {task_id}) - {description}\n" 
    
    await context.bot.send_message(
        chat_id=update.effective_chat.id,
        text=message
    )


async def button_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Handles ALL button clicks that do NOT start a conversation.
    """
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    data = query.data
    
    try:
        if data.startswith("complete:"):
            task_id = int(data.split(':')[1])
            database.complete_task(user_id, task_id)
            
            new_keyboard = build_tasks_keyboard(user_id)
            text = "Your pending tasks:" if new_keyboard else "All tasks completed! 🎉"
            await query.edit_message_text(text=text, reply_markup=new_keyboard)

        elif data.startswith("delete:"):
            task_id = int(data.split(':')[1])
            database.delete_task(user_id, task_id)

            new_keyboard = build_tasks_keyboard(user_id)
            text = "Your pending tasks:" if new_keyboard else "All tasks completed! 🎉"
            await query.edit_message_text(text=text, reply_markup=new_keyboard)
        
        elif data.startswith("edit_menu:"):
            task_id = int(data.split(':')[1])
            
        
            task_details = database.get_task_details(user_id, task_id)
            
            if not task_details:
                await query.edit_message_text(text="Error: Task not found.")
                return
            
            description, due_date_str = task_details
            
            date_text = "Not set"
            if due_date_str:
                try:
                    due_date_obj = datetime.datetime.fromisoformat(due_date_str)
                    date_text = due_date_obj.strftime('%A, %d %B') # E.g., "Wednesday, 12 November"
                except (ValueError, TypeError):
                    date_text = "Invalid date"

            message_text = (
                f"✏️ **Editing Task**\n\n"
                f"**Description:** {description}\n"
                f"**Due:** {date_text}\n\n"
                f"What would you like to change?"
            )
        
            edit_keyboard = InlineKeyboardMarkup([
                [InlineKeyboardButton("Edit Description", callback_data=f"edit_desc:{task_id}")],
                [InlineKeyboardButton("Edit Date", callback_data=f"edit_date:{task_id}")],
                [InlineKeyboardButton("⬅️ Back to list", callback_data="back_to_list")]
            ])
            
            await query.edit_message_text(text=message_text, reply_markup=edit_keyboard)
        

        elif data == "back_to_list":
            new_keyboard = build_tasks_keyboard(user_id)
            text = "Your pending tasks:" if new_keyboard else "You have no pending tasks! 🎉"
            await query.edit_message_text(text=text, reply_markup=new_keyboard)
            
    except Exception as e:
        logging.error(f"Error in button_handler: {e}")
        await query.edit_message_text(text="Error processing action.")


async def start_convo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Starts the conversation to CREATE a new task.
    """
    context.user_data.clear()
    await update.message.reply_text(
        "Okay! Let's add a new task.\n"
        "First, what is the description?\n\n"
        "Type /cancel to abort."
    )
    return STATE_DESCRIPTION

async def ask_due_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Saves the description and asks for the due date (for CREATE).
    """
    context.user_data['description'] = update.message.text
    
    await update.message.reply_text(
        f"Great! Task: '{context.user_data['description']}'.\n\n"
        "Now, when is it due? (e.g., 'tomorrow', 'next Monday', 'no')."
    )
    return STATE_DUE_DATE

async def save_task(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Saves the complete NEW task to the database.
    """
    user_id = update.effective_user.id
    task_description = context.user_data['description']
    user_date_text = update.message.text.lower()
    
    due_date = None
    if user_date_text not in ('no', 'none', 'never'):
        due_date = dateparser.parse(
            user_date_text, 
            languages=['en'], 
            settings={'PREFER_DATES_FROM': 'future', 'TIMEZONE': 'Europe/Madrid'}
        )
        if not due_date:
            await update.message.reply_text(
                "I didn't understand that date... 😅\n"
                "Please try again (e.g., 'tomorrow', '20/12') or type 'no'."
            )
            return STATE_DUE_DATE

    database.add_task(user_id, task_description, due_date)
    date_feedback = f" with due date {due_date.strftime('%A %d')}" if due_date else " with no due date"
    await update.message.reply_text(
        f"✅ Task saved! '{task_description}'{date_feedback}."
    )
    
    context.user_data.clear()
    return ConversationHandler.END


async def ask_new_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Starts the description edit. Triggered by a button.
    """
    query = update.callback_query
    await query.answer()
    
    task_id = int(query.data.split(':')[1])
    context.user_data['task_to_edit'] = task_id
    
    await query.edit_message_text(
        text="Understood. What is the new text for this task?\n\nType /cancel to abort."
    )
    return STATE_EDIT_DESC

async def save_new_description(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Saves the new description received via message.
    """
    user_id = update.effective_user.id
    new_description = update.message.text
    task_id = context.user_data['task_to_edit']
    
    success = database.update_task_description(user_id, task_id, new_description)
    
    if success:
        await update.message.reply_text(f"Description updated to: '{new_description}'!")
    else:
        await update.message.reply_text("Error: Could not update task.")
    
    context.user_data.clear()
    
    await list_tasks(update, context)
    return ConversationHandler.END

async def ask_new_due_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Starts the due date edit. Triggered by a button.
    """
    query = update.callback_query
    await query.answer()
    
    task_id = int(query.data.split(':')[1])
    context.user_data['task_to_edit'] = task_id
    
    await query.edit_message_text(
        text="Understood. What is the new date? (e.g., 'tomorrow', 'next Monday', 'no').\n\nType /cancel to abort."
    )
    return STATE_EDIT_DATE

async def save_new_due_date(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Saves the new date received via message.
    """
    user_id = update.effective_user.id
    user_date_text = update.message.text.lower()
    task_id = context.user_data['task_to_edit']
    
    due_date = None
    date_feedback = " with no due date"
    
    if user_date_text not in ('no', 'none', 'never'):
        due_date = dateparser.parse(
            user_date_text, 
            languages=['en'], 
            settings={'PREFER_DATES_FROM': 'future', 'TIMEZONE': 'Europe/Madrid'}
        )
        if not due_date:
            await update.message.reply_text(
                "I didn't understand that date... 😅\n"
                "Please try again (e.g., 'tomorrow', '20/12') or type 'no'."
            )
            return STATE_EDIT_DATE
        
        date_feedback = f" with due date {due_date.strftime('%A %d')}"

    success = database.update_task_due_date(user_id, task_id, due_date)
    
    if success:
        await update.message.reply_text(f"Date updated! It is now{date_feedback}.")
    else:
        await update.message.reply_text("Error: Could not update task.")
    
    context.user_data.clear()
    await list_tasks(update, context)
    return ConversationHandler.END


async def cancel_convo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """
    Cancels and ends the conversation, whether creating or editing.
    """
    message = "Operation cancelled."
    if 'task_to_edit' in context.user_data:
        message = "Edit cancelled."
    
    context.user_data.clear()
    await update.message.reply_text(message)
    
    await list_tasks(update, context)
    return ConversationHandler.END


async def check_reminders(context: ContextTypes.DEFAULT_TYPE):
    """
    Daily job to check for due tasks and send reminders.
    """
    today = datetime.datetime.now(TIMEZONE).date()
    logging.info(f"Running 'check_reminders' job for date: {today}")
    grouped_tasks = database.get_due_tasks_grouped_by_user(today)
    
    if not grouped_tasks:
        logging.info("No tasks found due today.")
        return

    for user_id, tasks in grouped_tasks.items():
        message = "Good morning! ☀️ You have these tasks due today:\n"
        for task_desc in tasks:
            message += f"\n· {task_desc}"
        try:
            await context.bot.send_message(chat_id=user_id, text=message)
            logging.info(f"Reminder sent to {user_id} with {len(tasks)} tasks.")
        except Forbidden:
            logging.warning(f"Could not send reminder to {user_id}. Bot was blocked.")
        except Exception as e:
            logging.error(f"Error sending reminder to {user_id}: {e}")


def main():
    """
    Main function to configure and run the bot.
    """
    database.init_db()

    TOKEN = os.environ.get("TELEGRAM_TOKEN")
    if not TOKEN:
        print("Error: TELEGRAM_TOKEN not found in .env file")
        return

    application = ApplicationBuilder().token(TOKEN).build()
    
    # The ConversationHandler now manages both CREATION and EDITING.
    convo_handler = ConversationHandler(
        entry_points=[
            # Entry points for CREATING
            CommandHandler('newtask', start_convo),
            
            # Entry points for EDITING (from buttons)
            CallbackQueryHandler(pattern="^edit_desc:.*$", callback=ask_new_description),
            CallbackQueryHandler(pattern="^edit_date:.*$", callback=ask_new_due_date)
        ],
        states={
            # States for CREATING
            STATE_DESCRIPTION: [MessageHandler(filters.TEXT & ~filters.COMMAND, ask_due_date)],
            STATE_DUE_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, save_task)],
            
            # States for EDITING
            STATE_EDIT_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, save_new_description)],
            STATE_EDIT_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, save_new_due_date)]
        },
        fallbacks=[CommandHandler('cancel', cancel_convo)],
        # Use per_message=False based on the warning log from previous steps
        per_message=False
    )
    
    application.add_handler(convo_handler) # Conversation handler must be first!
    
    application.add_handler(CommandHandler('start', start))
    application.add_handler(CommandHandler('listtasks', list_tasks))
    application.add_handler(CommandHandler('listcompleted', list_completed))
    
    # The button_handler manages 'complete', 'delete', 'edit_menu', 'back_to_list'
    application.add_handler(CallbackQueryHandler(button_handler))
    
    job_queue = application.job_queue
    
    # Check if job_queue was initialised (it might be None if requirements aren't met)
    if job_queue:
        reminder_time = datetime.time(hour=9, minute=0, tzinfo=TIMEZONE)
        job_queue.run_daily(
            check_reminders, 
            time=reminder_time, 
            name="daily_reminder_check"
        )
        print(f"Bot is running (with Task Editing)...")
        print(f"Daily reminder scheduled for {reminder_time} ({TIMEZONE})")
    else:
        print("Bot is running (with Task Editing)...")
        print("WARNING: JobQueue not found. Reminders are disabled.")
        print("Ensure you installed with: pip install \"python-telegram-bot[job-queue]\"")

    
    application.run_polling()

if __name__ == '__main__':
    main()