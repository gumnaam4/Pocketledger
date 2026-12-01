from database.db import connect


def set_budget(month: str, category: str, allocated_paise: int) -> None:
    conn = connect()
    try:
        conn.execute(
            "INSERT INTO budgets(month,category,allocated_paise) VALUES (?,?,?) "
            "ON CONFLICT(month,category) DO UPDATE SET allocated_paise=excluded.allocated_paise",
            (month, category, allocated_paise),
        )
        conn.commit()
    finally:
        conn.close()


def budget_status(month: str) -> list[dict]:
    conn = connect()
    try:
        rows = conn.execute(
            "SELECT * FROM budgets WHERE month=? ORDER BY category", (month,)
        ).fetchall()
        result = []
        for row in rows:
            if row["category"] == "Total":
                spent = conn.execute(
                    "SELECT COALESCE(SUM(amount_paise),0) FROM transactions "
                    "WHERE transaction_type='expense' AND substr(transaction_date,1,7)=?",
                    (month,),
                ).fetchone()[0]
            else:
                spent = conn.execute(
                    "SELECT COALESCE(SUM(amount_paise),0) FROM transactions "
                    "WHERE transaction_type='expense' AND category=? AND substr(transaction_date,1,7)=?",
                    (row["category"], month),
                ).fetchone()[0]
            remaining = row["allocated_paise"] - spent
            percentage = (spent * 100 / row["allocated_paise"]) if row["allocated_paise"] else 0
            result.append({
                "category": row["category"],
                "allocated_paise": row["allocated_paise"],
                "spent_paise": spent,
                "remaining_paise": remaining,
                "percentage": percentage,
            })
        return result
    finally:
        conn.close()
