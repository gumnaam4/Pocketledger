from datetime import datetime

from database.db import connect, utc_now
from utils.formatting import rupees_to_paise


def add_income(amount_paise: int, account_id: int, category: str, date: str,
               payment_method: str = "UPI", title: str = "", description: str = "",
               notes: str = "", paid_by_participant_id: int = 1) -> int:
    conn = connect()
    now = utc_now()
    try:
        cur = conn.execute(
            "INSERT INTO transactions(transaction_type,title,amount_paise,account_id,category,"
            "payment_method,transaction_date,paid_by_participant_id,expense_type,description,notes,created_at,updated_at) "
            "VALUES ('income',?,?,?,?,?,?,?,?,?,?,?,?)",
            (title or category, amount_paise, account_id, category, payment_method, date,
             paid_by_participant_id, "personal", description, notes, now, now),
        )
        conn.commit()
        return cur.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def add_expense(amount_paise: int, account_id: int, category: str, subcategory: str,
                date: str, time_value: str = "", title: str = "", payment_method: str = "UPI",
                expense_type: str = "personal", paid_by_participant_id: int = 1,
                description: str = "", notes: str = "") -> int:
    conn = connect()
    now = utc_now()
    try:
        cur = conn.execute(
            "INSERT INTO transactions(transaction_type,title,amount_paise,account_id,category,"
            "subcategory,payment_method,transaction_date,transaction_time,paid_by_participant_id,"
            "expense_type,description,notes,created_at,updated_at) "
            "VALUES ('expense',?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (title or subcategory or category, amount_paise, account_id, category, subcategory,
             payment_method, date, time_value, paid_by_participant_id, expense_type,
             description, notes, now, now),
        )
        conn.commit()
        return cur.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def transfer_money(amount_paise: int, from_account_id: int, to_account_id: int,
                   date: str, notes: str = "") -> tuple[int, int]:
    if from_account_id == to_account_id:
        raise ValueError("Source and destination accounts must be different")
    conn = connect()
    now = utc_now()
    try:
        out_cur = conn.execute(
            "INSERT INTO transactions(transaction_type,title,amount_paise,account_id,category,"
            "payment_method,transaction_date,expense_type,description,notes,transfer_account_id,created_at,updated_at)"
            " VALUES ('transfer_out','Account transfer',?,?,'Transfer','Internal',?,'personal','',?, ?,?,?)",
            (amount_paise, from_account_id, date, notes, to_account_id, now, now),
        )
        in_cur = conn.execute(
            "INSERT INTO transactions(transaction_type,title,amount_paise,account_id,category,"
            "payment_method,transaction_date,expense_type,description,notes,transfer_account_id,created_at,updated_at)"
            " VALUES ('transfer_in','Account transfer',?,?,'Transfer','Internal',?,'personal','',?, ?,?,?)",
            (amount_paise, to_account_id, date, notes, from_account_id, now, now),
        )
        conn.commit()
        return out_cur.lastrowid, in_cur.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def delete_transaction(transaction_id: int) -> None:
    conn = connect()
    try:
        conn.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))
        conn.commit()
    finally:
        conn.close()


def get_transactions(start: str = "", end: str = "", limit: int = 500) -> list[dict]:
    conn = connect()
    try:
        clauses = []
        params = []
        if start:
            clauses.append("t.transaction_date >= ?")
            params.append(start)
        if end:
            clauses.append("t.transaction_date <= ?")
            params.append(end)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = conn.execute(
            "SELECT t.*, a.name AS account_name FROM transactions t "
            "LEFT JOIN accounts a ON a.id = t.account_id" + where +
            " ORDER BY t.transaction_date DESC, t.id DESC LIMIT ?",
            (*params, limit),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
