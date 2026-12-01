import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from config import DB_PATH
from database.schema import SCHEMA_SQL


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db() -> None:
    conn = connect()
    try:
        conn.executescript(SCHEMA_SQL)
        seed(conn)
        conn.commit()
    finally:
        conn.close()


def seed(conn: sqlite3.Connection) -> None:
    now = utc_now()
    defaults = [
        ("currency", "INR"),
        ("user_name", "Me"),
        ("friend_name", "Friend"),
        ("theme", "dark"),
        ("pin", ""),
    ]
    conn.executemany(
        "INSERT OR IGNORE INTO application_settings(key, value) VALUES (?, ?)",
        defaults,
    )
    conn.execute(
        "INSERT OR IGNORE INTO participants(id, name, kind, created_at) VALUES (1, 'Me', 'personal', ?)",
        (now,),
    )
    conn.execute(
        "INSERT OR IGNORE INTO participants(id, name, kind, created_at) VALUES (2, 'Friend', 'friend', ?)",
        (now,),
    )
    for name, account_type in (
        ("Main Bank Account", "Bank"),
        ("UPI", "UPI"),
        ("Cash", "Cash"),
        ("Other Account", "Other"),
    ):
        conn.execute(
            "INSERT OR IGNORE INTO accounts(name, account_type, opening_balance_paise, description, created_at) "
            "VALUES (?, ?, 0, '', ?)",
            (name, account_type, now),
        )

    expense_categories = {
        "Food & Dining": ["Breakfast", "Lunch", "Dinner", "Snacks", "Restaurants", "Online food orders", "Tea and coffee"],
        "Accommodation": ["Rent", "Security deposit", "Electricity", "Water", "Maintenance", "Internet"],
        "Transportation": ["Auto", "Cab", "Metro", "Bus", "Train", "Fuel", "Other travel"],
        "Groceries": ["Vegetables", "Fruits", "Milk", "Household items", "Snacks"],
        "Personal": ["Shopping", "Clothing", "Personal care", "Medicines", "Miscellaneous"],
        "Entertainment": ["Movies", "Outings", "Activities"],
        "Other": ["Emergency", "Unexpected expenses", "Miscellaneous"],
    }
    for parent, children in expense_categories.items():
        conn.execute(
            "INSERT OR IGNORE INTO categories(name, parent_name, kind) VALUES (?, '', 'expense')",
            (parent,),
        )
        conn.executemany(
            "INSERT OR IGNORE INTO categories(name, parent_name, kind) VALUES (?, ?, 'expense')",
            [(child, parent) for child in children],
        )
    for income_category in (
        "Money from Home",
        "Internship Stipend",
        "Money Received from Friend",
        "Refund",
        "Other Income",
    ):
        conn.execute(
            "INSERT OR IGNORE INTO categories(name, parent_name, kind) VALUES (?, '', 'income')",
            (income_category,),
        )
    conn.execute(
        "INSERT OR IGNORE INTO internship_settings(id) VALUES (1)"
    )
