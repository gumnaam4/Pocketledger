from database.db import connect, utc_now


def add_shared_expense(amount_paise: int, account_id: int, date: str, title: str,
                       paid_by_participant_id: int, category: str, split_type: str,
                       shares: dict[int, int], payment_method: str = "UPI",
                       subcategory: str = "", notes: str = "") -> int:
    if amount_paise <= 0:
        raise ValueError("Amount must be positive")
    if sum(shares.values()) != amount_paise:
        raise ValueError("Individual shares must equal the total amount")
    conn = connect()
    now = utc_now()
    try:
        cur = conn.execute(
            "INSERT INTO transactions(transaction_type,title,amount_paise,account_id,category,"
            "subcategory,payment_method,transaction_date,paid_by_participant_id,expense_type,"
            "description,notes,created_at,updated_at)"
            " VALUES ('expense',?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (title, amount_paise, account_id, category, subcategory, payment_method, date,
             paid_by_participant_id, "shared", "", notes, now, now),
        )
        transaction_id = cur.lastrowid
        shared_cur = conn.execute(
            "INSERT INTO shared_expenses(transaction_id,paid_by_participant_id,split_type,total_amount_paise,notes)"
            " VALUES (?,?,?,?,?)",
            (transaction_id, paid_by_participant_id, split_type, amount_paise, notes),
        )
        shared_expense_id = shared_cur.lastrowid
        conn.executemany(
            "INSERT INTO expense_splits(shared_expense_id,participant_id,share_paise) VALUES (?,?,?)",
            [(shared_expense_id, participant_id, share) for participant_id, share in shares.items()],
        )
        conn.commit()
        return transaction_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def settlement_summary() -> dict:
    conn = connect()
    try:
        i_paid = conn.execute(
            "SELECT COALESCE(SUM(es.share_paise),0) FROM expense_splits es "
            "JOIN shared_expenses se ON se.id=es.shared_expense_id "
            "WHERE se.paid_by_participant_id=1 AND es.participant_id=2"
        ).fetchone()[0]
        friend_paid = conn.execute(
            "SELECT COALESCE(SUM(es.share_paise),0) FROM expense_splits es "
            "JOIN shared_expenses se ON se.id=es.shared_expense_id "
            "WHERE se.paid_by_participant_id=2 AND es.participant_id=1"
        ).fetchone()[0]
        friend_settled = conn.execute(
            "SELECT COALESCE(SUM(amount_paise),0) FROM settlements "
            "WHERE paid_by_participant_id=2 AND received_by_participant_id=1"
        ).fetchone()[0]
        i_settled = conn.execute(
            "SELECT COALESCE(SUM(amount_paise),0) FROM settlements "
            "WHERE paid_by_participant_id=1 AND received_by_participant_id=2"
        ).fetchone()[0]
        receivable = i_paid - friend_settled
        payable = friend_paid - i_settled
        net = receivable - payable
        return {
            "i_paid_for_friend": i_paid,
            "friend_paid_for_me": friend_paid,
            "friend_settled": friend_settled,
            "i_settled": i_settled,
            "receivable": max(receivable, 0),
            "payable": max(payable, 0),
            "net": net,
        }
    finally:
        conn.close()
