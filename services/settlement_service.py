from database.db import connect, utc_now


def add_settlement(amount_paise: int, paid_by: int, received_by: int, account_id: int,
                   date: str, payment_method: str = "UPI", notes: str = "") -> int:
    if paid_by == received_by:
        raise ValueError("Paid by and received by must be different")
    if amount_paise <= 0:
        raise ValueError("Settlement amount must be positive")
    conn = connect()
    now = utc_now()
    try:
        cur = conn.execute(
            "INSERT INTO settlements(settlement_date,amount_paise,paid_by_participant_id,"
            "received_by_participant_id,account_id,payment_method,notes,created_at)"
            " VALUES (?,?,?,?,?,?,?,?)",
            (date, amount_paise, paid_by, received_by, account_id, payment_method, notes, now),
        )
        settlement_id = cur.lastrowid
        if received_by == 1:
            conn.execute(
                "INSERT INTO transactions(transaction_type,title,amount_paise,account_id,category,"
                "payment_method,transaction_date,expense_type,notes,created_at,updated_at)"
                " VALUES ('settlement_in','Settlement received',?,?,?,?,?,'personal',?,?,?)",
                (amount_paise, account_id, "Settlement", "Internal", date, notes, now, now),
            )
        if paid_by == 1:
            conn.execute(
                "INSERT INTO transactions(transaction_type,title,amount_paise,account_id,category,"
                "payment_method,transaction_date,expense_type,notes,created_at,updated_at)"
                " VALUES ('settlement_out','Settlement paid',?,?,?,?,?,'personal',?,?,?)",
                (amount_paise, account_id, "Settlement", "Internal", date, notes, now, now),
            )
        conn.commit()
        return settlement_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
