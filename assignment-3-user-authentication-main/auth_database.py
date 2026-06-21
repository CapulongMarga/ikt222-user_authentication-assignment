import sqlite3
import pathlib
from passlib.hash import bcrypt
from typing import Optional
import logging

logging.getLogger("passlib.handlers.bcrypt").setLevel(logging.ERROR)

DATABASE_PATH = pathlib.Path(__file__).parent / "posts.db"

def connect():
    con = sqlite3.connect(str(DATABASE_PATH))
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con 

def setup_auth_database():
    con = connect()
    cur = con.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    email TEXT UNIQUE,
    password_hash TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT,
    last_login_at TEXT
)
""")

    cur.execute("CREATE INDEX IF NOT EXISTS idx_users_username ON users(username)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS login_attempts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        username_or_email TEXT NOT NULL,
        ip_address TEXT,
        success INTEGER NOT NULL,
        occurred_at TEXT NOT NULL DEFAULT (datetime('now')),
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)
    cur.execute("CREATE INDEX IF NOT EXISTS idx_login_attempts_time ON login_attempts(occurred_at)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_login_attempts_user ON login_attempts(user_id)")

    con.commit()
    con.close()

def hashed_password(plain_password: str) -> str:
    return bcrypt.hash(plain_password)

def verify_password(plain_password: str, password_hash: str) -> bool:
    try:
        return bcrypt.verify(plain_password, password_hash)
    except Exception:
        return False
    
def create_user(username: str, email: str, plain_password:str) -> int:
    con = connect()
    cur = con.cursor()
    cur.execute(
         "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
        (username, email, hashed_password(plain_password))
    )
    con.commit()
    uid = cur.lastrowid
    con.close()
    return uid

def find_user_by_username(username: str):
    con = connect()
    cur = con.cursor()
    cur.execute("SELECT * FROM users WHERE username = ?", (username,))
    row = cur.fetchone()
    con.close()
    return row

def find_user_by_email(email:str):
    con = connect()
    cur = con.cursor()
    cur.execute("SELECT * FROM users WHERE email = ?", (email,))
    row = cur.fetchone()
    con.close()
    return row

def log_login_attempt(user_id: Optional[int], username_or_email: str, ip_address: Optional[str], success: bool) -> None:
    con = connect()
    cur = con.cursor()
    cur.execute(
        "INSERT INTO login_attempts (user_id, username_or_email, ip_address, success) VALUES (?, ?, ?, ?)",
        (user_id, username_or_email, ip_address, 1 if success else 0)
    )
    con.commit()
    con.close()

def log_last_login(user_id: int) -> None:
    con = connect()
    cur = con.cursor()
    cur.execute(
        "UPDATE users SET last_login_at = datetime('now'), updated_at = datetime('now') WHERE id = ?",
        (user_id,)
    )
    con.commit()
    con.close()


if __name__ == "__main__":
    setup_auth_database()
