from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent
DB_PATH = BASE / "data" / "signatures.db"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS signatures (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                image_path TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )"""
        )
        conn.commit()


def _hash(password: str) -> str:
    return hashlib.sha256(password.encode("utf-8")).hexdigest() if password else ""


def create_user(username: str, password: str = "") -> int:
    username = username.strip()
    if not username:
        raise ValueError("Person name / ID is required")
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO users(username, password_hash) VALUES (?, ?)",
            (username, _hash(password)),
        )
        conn.commit()
        return int(cur.lastrowid)


def get_user(username: str):
    with connect() as conn:
        return conn.execute(
            "SELECT * FROM users WHERE lower(username)=lower(?)", (username.strip(),)
        ).fetchone()


def get_user_by_id(user_id: int):
    with connect() as conn:
        return conn.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()


def update_user(user_id: int, username: str, password: str | None = None) -> None:
    username = username.strip()
    if not username:
        raise ValueError("Person name / ID is required")
    with connect() as conn:
        if password is None:
            conn.execute("UPDATE users SET username=? WHERE id=?", (username, int(user_id)))
        else:
            conn.execute(
                "UPDATE users SET username=?, password_hash=? WHERE id=?",
                (username, _hash(password), int(user_id)),
            )
        conn.commit()


def delete_user(user_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM users WHERE id=?", (int(user_id),))
        conn.commit()


def add_signature(user_id: int, image_path: str) -> int:
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO signatures(user_id, image_path) VALUES (?, ?)",
            (int(user_id), image_path),
        )
        conn.commit()
        return int(cur.lastrowid)


def list_user_signatures(user_id: int) -> list[str]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT image_path FROM signatures WHERE user_id=? ORDER BY id", (int(user_id),)
        ).fetchall()
    return [str(row["image_path"]) for row in rows]


def list_user_signature_records(user_id: int) -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT id, image_path, created_at FROM signatures WHERE user_id=? ORDER BY id",
            (int(user_id),),
        ).fetchall()
    return [dict(row) for row in rows]


def update_signature(signature_id: int, image_path: str) -> None:
    with connect() as conn:
        conn.execute(
            "UPDATE signatures SET image_path=? WHERE id=?",
            (image_path, int(signature_id)),
        )
        conn.commit()


def delete_signature(signature_id: int) -> None:
    with connect() as conn:
        conn.execute("DELETE FROM signatures WHERE id=?", (int(signature_id),))
        conn.commit()


def list_users() -> list[dict]:
    with connect() as conn:
        rows = conn.execute(
            """SELECT u.id, u.username, COUNT(s.id) AS signature_count
               FROM users u LEFT JOIN signatures s ON s.user_id=u.id
               GROUP BY u.id, u.username ORDER BY u.username"""
        ).fetchall()
    return [dict(row) for row in rows]
