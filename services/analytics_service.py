from database.db import connect


def summary(start: str = "", end: str = "") -> dict:
    conn = connect()
    try:
        clauses = []
        params = []
        if start:
            clauses.append("transaction_date >= ?")
            params.append(start)
        if end:
            clauses.append("transaction_date <= ?")
            params.append(end)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        def sum_for(transaction_type: str) -> int:
            sql = "SELECT COALESCE(SUM(amount_paise),0) FROM transactions " + \
                  (" WHERE " + " AND ".join(clauses + ["transaction_type=?"])) if clauses else \
                  " WHERE transaction_type=?"
            return conn.execute(sql, (*params, transaction_type)).fetchone()[0]

        income = sum_for("income")
        expenses = sum_for("expense")
        return {
            "income_paise": income,
            "expense_paise": expenses,
            "personal_expense_paise": conn.execute(
                "SELECT COALESCE(SUM(amount_paise),0) FROM transactions "
                "WHERE transaction_type='expense' AND expense_type='personal'" +
                ((" AND " + " AND ".join(clauses)) if clauses else ""),
                tuple(params),
            ).fetchone()[0],
            "shared_expense_paise": conn.execute(
                "SELECT COALESCE(SUM(amount_paise),0) FROM transactions "
                "WHERE transaction_type='expense' AND expense_type='shared'" +
                ((" AND " + " AND ".join(clauses)) if clauses else ""),
                tuple(params),
            ).fetchone()[0],
        }
    finally:
        conn.close()


def category_totals(start: str = "", end: str = "") -> list[dict]:
    conn = connect()
    try:
        where = ["transaction_type='expense'"]
        params = []
        if start:
            where.append("transaction_date >= ?")
            params.append(start)
        if end:
            where.append("transaction_date <= ?")
            params.append(end)
        rows = conn.execute(
            "SELECT category, SUM(amount_paise) AS amount FROM transactions "
            "WHERE " + " AND ".join(where) +
            " GROUP BY category ORDER BY amount DESC",
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
