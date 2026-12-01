from database.db import connect


def account_balance(account_id: int) -> int:
    conn = connect()
    try:
        account = conn.execute("SELECT opening_balance_paise FROM accounts WHERE id = ?", (account_id,)).fetchone()
        if not account:
            return 0
        opening = account["opening_balance_paise"]
        credits = conn.execute(
            "SELECT COALESCE(SUM(amount_paise), 0) FROM transactions "
            "WHERE account_id = ? AND transaction_type IN ('income', 'transfer_in', 'settlement_in')",
            (account_id,),
        ).fetchone()[0]
        debits = conn.execute(
            "SELECT COALESCE(SUM(amount_paise), 0) FROM transactions "
            "WHERE account_id = ? AND transaction_type IN ('expense', 'transfer_out', 'settlement_out')",
            (account_id,),
        ).fetchone()[0]
        return opening + credits - debits
    finally:
        conn.close()


def all_account_balances() -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute("SELECT * FROM accounts WHERE is_active = 1 ORDER BY id").fetchall()
        return [
            {
                "id": row["id"],
                "name": row["name"],
                "account_type": row["account_type"],
                "opening_balance_paise": row["opening_balance_paise"],
                "balance_paise": account_balance(row["id"]),
            }
            for row in rows
        ]
    finally:
        conn.close()


def total_available_balance() -> int:
    return sum(item["balance_paise"] for item in all_account_balances())
