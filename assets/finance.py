"""Pure-Python financial calculations used by PocketLedger in Pyodide."""

import json
from collections import defaultdict
from datetime import date


def _integer(value, field):
    try:
        result = int(value or 0)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be a whole number of paise") from exc
    if result < 0:
        raise ValueError(f"{field} cannot be negative")
    return result


def dashboard_summary(state):
    accounts = state.get("accounts", [])
    transactions = state.get("transactions", [])
    balances = {
        str(account["id"]): _integer(account.get("opening_balance_paise"), "Opening balance")
        for account in accounts
    }

    income = 0
    expenses = 0
    personal_expenses = 0
    shared_expenses = 0
    gross_receivable = 0
    gross_payable = 0
    settled_receivable = 0
    settled_payable = 0
    category_totals = defaultdict(int)
    month_totals = defaultdict(lambda: {"income_paise": 0, "expense_paise": 0})

    for transaction in transactions:
        kind = transaction.get("type")
        amount = _integer(transaction.get("amount_paise"), "Transaction amount")
        account_id = str(transaction.get("account_id", ""))
        date_value = str(transaction.get("date", ""))
        month = date_value[:7]

        if kind == "income":
            income += amount
            month_totals[month]["income_paise"] += amount
            if account_id in balances:
                balances[account_id] += amount
        elif kind == "expense":
            expenses += amount
            month_totals[month]["expense_paise"] += amount
            category_totals[transaction.get("category") or "Other"] += amount
            if transaction.get("paid_by", "me") == "me":
                personal_expenses += amount
                if account_id in balances:
                    balances[account_id] -= amount
        elif kind == "shared":
            shared_expenses += amount
            my_share = _integer(transaction.get("my_share_paise"), "My share")
            friend_share = _integer(transaction.get("friend_share_paise"), "Friend's share")
            if my_share + friend_share != amount:
                raise ValueError("Shared expense shares must equal the total")
            personal_expenses += my_share
            category_totals[transaction.get("category") or "Other"] += my_share
            if transaction.get("paid_by", "me") == "me":
                expenses += amount
                month_totals[month]["expense_paise"] += amount
                gross_receivable += friend_share
                if account_id in balances:
                    balances[account_id] -= amount
            else:
                gross_payable += my_share
        elif kind == "transfer":
            target_id = str(transaction.get("target_account_id", ""))
            if account_id not in balances or target_id not in balances:
                raise ValueError("A transfer must reference two existing accounts")
            if account_id == target_id:
                raise ValueError("A transfer must use two different accounts")
            balances[account_id] -= amount
            balances[target_id] += amount
        elif kind == "settlement_in":
            settled_receivable += amount
            if account_id in balances:
                balances[account_id] += amount
        elif kind == "settlement_out":
            settled_payable += amount
            if account_id in balances:
                balances[account_id] -= amount

    receivable = max(gross_receivable - settled_receivable, 0)
    payable = max(gross_payable - settled_payable, 0)
    return {
        "total_balance_paise": sum(balances.values()),
        "income_paise": income,
        "expense_paise": expenses,
        "personal_expense_paise": personal_expenses,
        "shared_expense_paise": shared_expenses,
        "receivable_paise": receivable,
        "payable_paise": payable,
        "net_settlement_paise": receivable - payable,
        "accounts": [
            {
                **account,
                "balance_paise": balances[str(account["id"])],
            }
            for account in accounts
        ],
        "category_totals": [
            {"category": category, "amount_paise": amount}
            for category, amount in sorted(category_totals.items(), key=lambda item: item[1], reverse=True)
        ],
        "month_totals": [
            {"month": month, **values}
            for month, values in sorted(month_totals.items())
            if month
        ],
    }


def budget_status(state, month):
    spent_by_category = defaultdict(int)
    for transaction in state.get("transactions", []):
        if transaction.get("date", "")[:7] != month:
            continue
        if transaction.get("type") not in ("expense", "shared"):
            continue
        amount_field = "my_share_paise" if transaction.get("type") == "shared" else "amount_paise"
        spent_by_category[transaction.get("category") or "Other"] += _integer(
            transaction.get(amount_field), "Transaction amount"
        )

    spent_by_category["Total"] = sum(
        _integer(
            tx.get("my_share_paise") if tx.get("type") == "shared" else tx.get("amount_paise"),
            "Transaction amount",
        )
        for tx in state.get("transactions", [])
        if tx.get("date", "")[:7] == month and tx.get("type") in ("expense", "shared")
    )
    entries = state.get("budgets", {}).get(month, {})
    return [
        {
            "category": category,
            "allocated_paise": _integer(allocated, "Budget"),
            "spent_paise": spent_by_category.get(category, 0),
        }
        for category, allocated in sorted(entries.items())
    ]


def internship_summary(state, today=None):
    settings = state.get("internship", {})
    today = today or date.today().isoformat()
    start = settings.get("start_date") or today
    end = settings.get("end_date") or today
    try:
        start_date = date.fromisoformat(start)
        end_date = date.fromisoformat(end)
        today_date = date.fromisoformat(today)
    except ValueError as exc:
        raise ValueError("Internship dates must use YYYY-MM-DD format") from exc

    duration = max((end_date - start_date).days + 1, 0)
    completed = min(max((today_date - start_date).days + 1, 0), duration)
    remaining = max(duration - completed, 0)
    month_count = (remaining + 29) // 30
    finance = dashboard_summary(state)
    expected_income = (
        _integer(settings.get("monthly_stipend_paise"), "Stipend")
        + _integer(settings.get("expected_home_paise"), "Expected money from home")
    ) * month_count
    expected_expenses = sum(
        _integer(settings.get(key), key)
        for key in ("rent_paise", "electricity_paise", "other_recurring_paise")
    ) * month_count
    return {
        "duration_days": duration,
        "completed_days": completed,
        "remaining_days": remaining,
        "expected_income_paise": expected_income,
        "expected_expenses_paise": expected_expenses,
        "projected_balance_paise": finance["total_balance_paise"] + expected_income - expected_expenses,
    }


def dashboard_json(state_text):
    return json.dumps(dashboard_summary(json.loads(state_text)))


def budgets_json(state_text, month):
    return json.dumps(budget_status(json.loads(state_text), month))


def internship_json(state_text, today=None):
    return json.dumps(internship_summary(json.loads(state_text), today))
