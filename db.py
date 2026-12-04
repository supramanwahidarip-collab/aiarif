import sqlite3
import os

DB_NAME = os.path.join(os.path.dirname(os.path.abspath(__file__)), "arif_ai.db")


def get_db_connection():
    """Membuka koneksi SQLite dengan dukungan akses kolom via nama & foreign key."""
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Membuat tabel chat_sessions dan messages jika belum ada."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_sessions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL DEFAULT 'Obrolan Baru',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id INTEGER NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('user', 'model')),
            content TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
        )
    """)

    conn.commit()
    conn.close()
    print(f"Database berhasil diinisialisasi di: {DB_NAME}")


# --- Fungsi Helper CRUD ---

def create_session(title="Obrolan Baru"):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO chat_sessions (title) VALUES (?)", (title,))
    session_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return session_id


def get_all_sessions():
    conn = get_db_connection()
    sessions = conn.execute(
        "SELECT id, title, created_at FROM chat_sessions ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return [dict(row) for row in sessions]


def get_session_by_id(session_id):
    conn = get_db_connection()
    session = conn.execute(
        "SELECT id, title, created_at FROM chat_sessions WHERE id = ?",
        (session_id,)
    ).fetchone()
    conn.close()
    return dict(session) if session else None


def update_session_title(session_id, new_title):
    conn = get_db_connection()
    conn.execute(
        "UPDATE chat_sessions SET title = ? WHERE id = ?",
        (new_title, session_id)
    )
    conn.commit()
    conn.close()


def delete_session(session_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM chat_sessions WHERE id = ?", (session_id,))
    conn.commit()
    conn.close()


def add_message(session_id, role, content):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO messages (session_id, role, content) VALUES (?, ?, ?)",
        (session_id, role, content)
    )
    msg_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return msg_id


def get_messages_by_session(session_id):
    conn = get_db_connection()
    messages = conn.execute(
        """
        SELECT id, role, content, created_at
        FROM messages
        WHERE session_id = ?
        ORDER BY id ASC
        """,
        (session_id,)
    ).fetchall()
    conn.close()
    return [dict(row) for row in messages]


if __name__ == "__main__":
    init_db()