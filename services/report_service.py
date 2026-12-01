from pathlib import Path
from datetime import datetime

from config import REPORT_DIR
from database.db import connect, utc_now


def save_report_history(report_name: str, report_type: str, period_start: str,
                        period_end: str, file_path: Path) -> None:
    conn = connect()
    try:
        conn.execute(
            "INSERT INTO report_history(report_name,report_type,generation_date,period_start,period_end,file_path)"
            " VALUES (?,?,?,?,?,?)",
            (report_name, report_type, utc_now(), period_start, period_end, str(file_path)),
        )
        conn.commit()
    finally:
        conn.close()
