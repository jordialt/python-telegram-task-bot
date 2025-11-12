import sqlite3
import datetime
from collections import defaultdict

# Define the database file name
DB_NAME = 'data/tasks.db'

def init_db():
    """
    Initializes the database. 
    Creates the 'tasks' table with a new 'due_date' column.
    """
    with sqlite3.connect(DB_NAME) as con:
        cursor = con.cursor()
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                description TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pendiente',
                due_date TEXT DEFAULT NULL 
            )
        ''')
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_user_id ON tasks (user_id)")
        con.commit()

def add_task(user_id, description, due_date=None):
    """
    Adds a new task for a specific user, now including an optional due date.
    
    Args:
        user_id (int): The Telegram User ID.
        description (str): The text description of the task.
        due_date (datetime, optional): The due date of the task.
    """
    with sqlite3.connect(DB_NAME) as con:
        cursor = con.cursor()

        due_date_str = due_date.isoformat() if due_date else None
        
        cursor.execute(
            "INSERT INTO tasks (user_id, description, due_date) VALUES (?, ?, ?)", 
            (user_id, description, due_date_str)
        )
        con.commit()

def get_pending_tasks(user_id):
    """
    Retrieves all 'pendiente' tasks for a specific user, including due date.
    
    Args:
        user_id (int): The Telegram User ID.
            
    Returns:
        list: A list of tuples (id, description, due_date_str).
    """
    with sqlite3.connect(DB_NAME) as con:
        cursor = con.cursor()

        cursor.execute(
            "SELECT id, description, due_date FROM tasks WHERE status = 'pendiente' AND user_id = ?",
            (user_id,)
        )
        tasks = cursor.fetchall()
        return tasks

def complete_task(user_id, task_id):
    """
    Marks a task as 'completada' for a specific user.
    """
    with sqlite3.connect(DB_NAME) as con:
        cursor = con.cursor()
        cursor.execute(
            "UPDATE tasks SET status = 'completada' WHERE id = ? AND user_id = ? AND status = 'pendiente'", 
            (task_id, user_id)
        )
        con.commit()
        return cursor.rowcount > 0

def delete_task(user_id, task_id):
    """
    Deletes a task permanently for a specific user.
    """
    with sqlite3.connect(DB_NAME) as con:
        cursor = con.cursor()
        cursor.execute(
            "DELETE FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, user_id)
        )
        con.commit()
        return cursor.rowcount > 0

def get_completed_tasks(user_id):
    """
    Retrieves the 10 most recently completed tasks for a specific user.
    """
    with sqlite3.connect(DB_NAME) as con:
        cursor = con.cursor()
        cursor.execute(
            "SELECT id, description FROM tasks WHERE status = 'completada' AND user_id = ? ORDER BY id DESC LIMIT 10",
            (user_id,)
        )
        tasks = cursor.fetchall()
        return tasks

def get_due_tasks_grouped_by_user(today_date):
    """_summary_
    Search every pending task with due_date equals to today_date and group them by user_id.
    
    Args:
        today_date (datetime): The date to check for due tasks.
    
    Returns:
        dict: A dictionary where keys are user_ids and values are lists of (task_id, description)
    """
    tasks_by_user = defaultdict(list)
    today_iso = today_date.isoformat()

    with sqlite3.connect (DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT user_id, description" \
            "FROM tasks" \
            "WHERE status = 'pendiente' AND due_date = DATE(?)
            """,
            (today_iso,)
        )
        for user_id, description in cursor.fetchall():
            tasks_by_user[user_id].append(description)
    
    return tasks_by_user
    
def update_task_description(user_id, task_id, new_description):
    """
    Updates the description of a specific task for a specific user.
    
    Args:
        user_id (int): The Telegram User ID.
        task_id (int): The unique ID of the task to update.
        new_description (str): The new description text.
            
    Returns:
        bool: True if a task was updated, False otherwise.
    """
    with sqlite3.connect(DB_NAME) as con:
        cursor = con.cursor()
        cursor.execute(
            "UPDATE tasks SET description = ? WHERE id = ? AND user_id = ?", 
            (new_description, task_id, user_id)
        )
        con.commit()
        return cursor.rowcount > 0

def update_task_due_date(user_id, task_id, new_due_date):
    """
    Updates the due date of a specific task for a specific user.
    
    Args:
        user_id (int): The Telegram User ID.
        task_id (int): The unique ID of the task to update.
        new_due_date (datetime, optional): The new due date. Can be None.
            
    Returns:
        bool: True if a task was updated, False otherwise.
    """
    due_date_str = new_due_date.isoformat() if new_due_date else None
    
    with sqlite3.connect(DB_NAME) as con:
        cursor = con.cursor()
        cursor.execute(
            "UPDATE tasks SET due_date = ? WHERE id = ? AND user_id = ?", 
            (due_date_str, task_id, user_id)
        )
        con.commit()
        return cursor.rowcount > 0

def get_task_details(user_id, task_id):
    """
    Obtiene los detalles completos (descripción y fecha) de una sola tarea.
    
    Args:
        user_id (int): El ID del usuario de Telegram.
        task_id (int): El ID de la tarea a buscar.
            
    Returns:
        tuple: (description, due_date_str) o None si no se encuentra.
    """
    with sqlite3.connect(DB_NAME) as con:
        cursor = con.cursor()
        cursor.execute(
            "SELECT description, due_date FROM tasks WHERE id = ? AND user_id = ?",
            (task_id, user_id)
        )
        task = cursor.fetchone() 
        return task