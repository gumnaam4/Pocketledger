from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
REPORT_DIR = BASE_DIR / "reports"
BACKUP_DIR = BASE_DIR / "backups"
DB_PATH = DATA_DIR / "pocketledger.db"

for directory in (DATA_DIR, REPORT_DIR, BACKUP_DIR):
    directory.mkdir(parents=True, exist_ok=True)
