"""SQLite 持久化：todos 表（轻量级，使用 Python 内置 sqlite3，无需额外依赖）。"""
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

DB_PATH = Path(__file__).resolve().parent.parent / "studyagent.db"


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = _connect()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                deadline TEXT,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def create_todo(title: str, deadline: Optional[str] = None) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    conn = _connect()
    try:
        cur = conn.execute(
            "INSERT INTO todos (title, deadline, status, created_at) VALUES (?, ?, 'pending', ?)",
            (title, deadline, now),
        )
        conn.commit()
        todo_id = cur.lastrowid
    finally:
        conn.close()
    return {
        "id": todo_id,
        "title": title,
        "deadline": deadline,
        "status": "pending",
        "created_at": now,
    }


def list_todos(status: Optional[str] = None) -> List[dict]:
    conn = _connect()
    try:
        if status:
            rows = conn.execute(
                "SELECT * FROM todos WHERE status = ? ORDER BY id DESC", (status,)
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM todos ORDER BY id DESC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_todo(todo_id: int) -> Optional[dict]:
    conn = _connect()
    try:
        row = conn.execute("SELECT * FROM todos WHERE id = ?", (todo_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def update_todo_status(todo_id: int, status: str) -> bool:
    conn = _connect()
    try:
        cur = conn.execute("UPDATE todos SET status = ? WHERE id = ?", (status, todo_id))
        conn.commit()
        return cur.rowcount > 0
    finally:
        conn.close()


# 启动时初始化表结构
init_db()
