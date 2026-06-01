from __future__ import annotations

import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

DB_FILE = Path(__file__).resolve().parents[1] / "chat_history.db"


def get_db_connection() -> sqlite3.Connection:
    """Create and return a connection to the SQLite database."""
    conn = sqlite3.connect(str(DB_FILE))
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Initialize the database tables if they do not exist."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        
        # Create sessions table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                session_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        
        # Create messages table
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                image_path TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (session_id) REFERENCES sessions (session_id) ON DELETE CASCADE
            )
            """
        )
        conn.commit()


def create_session(session_id: str, title: str) -> None:
    """Create a new chat session."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT OR IGNORE INTO sessions (session_id, title) VALUES (?, ?)",
            (session_id, title),
        )
        conn.commit()


def get_all_sessions() -> list[dict[str, Any]]:
    """Retrieve all sessions ordered by creation time descending."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT session_id, title, created_at FROM sessions ORDER BY created_at DESC")
        return [dict(row) for row in cursor.fetchall()]


def delete_session(session_id: str) -> None:
    """Delete a session and all its messages."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        # Cascade delete is handled manually since SQLite foreign key constraints are off by default
        cursor.execute("DELETE FROM messages WHERE session_id = ?", (session_id,))
        cursor.execute("DELETE FROM sessions WHERE session_id = ?", (session_id,))
        conn.commit()


def update_session_title(session_id: str, title: str) -> None:
    """Update the title of a chat session."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE sessions SET title = ? WHERE session_id = ?",
            (title, session_id),
        )
        conn.commit()


def save_message(session_id: str, role: str, content: str, image_path: str | None = None) -> None:
    """Save a chat message to the database."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO messages (session_id, role, content, image_path) VALUES (?, ?, ?, ?)",
            (session_id, role, content, image_path),
        )
        conn.commit()


def get_messages(session_id: str) -> list[dict[str, Any]]:
    """Retrieve all messages for a specific session ordered by timestamp ascending."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT role, content, image_path, timestamp FROM messages WHERE session_id = ? ORDER BY id ASC",
            (session_id,),
        )
        return [dict(row) for row in cursor.fetchall()]

# Initialize on import
init_db()
