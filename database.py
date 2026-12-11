import sqlite3

# Имя базы данных изменено на v7, чтобы создать новую с правильными колонками
DB = "knowledge_v7.db"

def get_conn():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    conn.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT, subject TEXT, title TEXT, content TEXT)")
    conn.execute("CREATE TABLE IF NOT EXISTS chats (id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT, title TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS chat_history (id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id INTEGER, device_id TEXT, role TEXT, text TEXT, timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)")
    conn.execute("CREATE TABLE IF NOT EXISTS images (id INTEGER PRIMARY KEY AUTOINCREMENT, device_id TEXT, filename TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP)")
    conn.commit()
    conn.close()

# --- КАРТИНКИ ---
def add_image(device_id, filename):
    conn = get_conn()
    conn.execute("INSERT INTO images (device_id, filename) VALUES (?, ?)", (device_id, filename))
    conn.commit()
    conn.close()

def get_images(device_id):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM images WHERE device_id = ? ORDER BY id DESC", (device_id,)).fetchall()
    conn.close()
    return rows

def delete_image(image_id):
    conn = get_conn()
    row = conn.execute("SELECT filename FROM images WHERE id = ?", (image_id,)).fetchone()
    if row:
        import os
        filepath = os.path.join('uploads', row['filename'])
        if os.path.exists(filepath):
            os.remove(filepath)
        conn.execute("DELETE FROM images WHERE id = ?", (image_id,))
        conn.commit()
    conn.close()

# --- КОНСПЕКТЫ ---
def add_note(device_id, subject, title, content):
    conn = get_conn()
    conn.execute("INSERT INTO notes (device_id, subject, title, content) VALUES (?, ?, ?, ?)", (device_id, subject, title, content))
    conn.commit()
    conn.close()

def get_all_notes(device_id):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM notes WHERE device_id = ?", (device_id,)).fetchall()
    conn.close()
    return rows

def get_notes_by_subject(device_id, subject):
    conn = get_conn()
    if subject == "Все предметы":
        rows = conn.execute("SELECT * FROM notes WHERE device_id = ?", (device_id,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM notes WHERE device_id = ? AND subject = ?", (device_id, subject)).fetchall()
    conn.close()
    return rows

def delete_note_by_id(note_id):
    conn = get_conn()
    conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
    conn.commit()
    conn.close()

def get_all_subjects(device_id):
    conn = get_conn()
    rows = conn.execute("SELECT DISTINCT subject FROM notes WHERE device_id = ?", (device_id,)).fetchall()
    conn.close()
    return [row['subject'] for row in rows if row['subject']]

# --- ЧАТЫ ---
def create_chat(device_id, title="Новый диалог"):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("INSERT INTO chats (device_id, title) VALUES (?, ?)", (device_id, title))
    chat_id = cur.lastrowid
    conn.commit()
    conn.close()
    return chat_id

def get_user_chats(device_id):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM chats WHERE device_id = ? ORDER BY id DESC", (device_id,)).fetchall()
    conn.close()
    return rows

def delete_chat(chat_id, device_id):
    conn = get_conn()
    conn.execute("DELETE FROM chats WHERE id = ? AND device_id = ?", (chat_id, device_id))
    conn.execute("DELETE FROM chat_history WHERE chat_id = ? AND device_id = ?", (chat_id, device_id))
    conn.commit()
    conn.close()

def rename_chat(chat_id, new_title):
    conn = get_conn()
    conn.execute("UPDATE chats SET title = ? WHERE id = ?", (new_title, chat_id))
    conn.commit()
    conn.close()

# --- ИСТОРИЯ ЧАТА ---
def add_message(chat_id, device_id, role, text):
    conn = get_conn()
    conn.execute("INSERT INTO chat_history (chat_id, device_id, role, text) VALUES (?, ?, ?, ?)", (chat_id, device_id, role, text))
    conn.commit()
    conn.close()

def get_chat_history(chat_id):
    conn = get_conn()
    rows = conn.execute("SELECT role, text FROM chat_history WHERE chat_id = ? ORDER BY id ASC", (chat_id,)).fetchall()
    conn.close()
    return rows

def get_all_user_history(device_id, limit=10):
    conn = get_conn()
    rows = conn.execute("SELECT role, text FROM chat_history WHERE device_id = ? ORDER BY id DESC LIMIT ?", (device_id, limit)).fetchall()
    conn.close()
    return list(reversed(rows))