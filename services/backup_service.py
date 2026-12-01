import sqlite3
from datetime import datetime
from pathlib import Path

from config import DB_PATH, BACKUP_DIR


def create_backup(label: str = "automatic") -> Path:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    destination = BACKUP_DIR / f"pocketledger_backup_{timestamp}_{label}.db"
    source = sqlite3.connect(DB_PATH)
    target = sqlite3.connect(destination)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    return destination


def validate_database(path: Path) -> bool:
    conn = sqlite3.connect(path)
    try:
        result = conn.execute("PRAGMA integrity_check").fetchone()
        return bool(result and result[0] == "ok")
    finally:
        conn.close()


def restore_backup(path: Path) -> None:
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)
    if not validate_database(path):
        raise ValueError("The selected backup failed SQLite integrity validation")
    create_backup("before_restore")
    source = sqlite3.connect(path)
    target = sqlite3.connect(DB_PATH)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
