import tempfile
from pathlib import Path

import pytest

import database.db as db
from services.balance_service import account_balance, total_available_balance
from services.transaction_service import add_income, add_expense, transfer_money
from services.shared_expense_service import add_shared_expense, settlement_summary
from services.settlement_service import add_settlement


@pytest.fixture(autouse=True)
def isolated_database(monkeypatch):
    temp_dir = tempfile.TemporaryDirectory()
    path = Path(temp_dir.name) / "test.db"
    monkeypatch.setattr(db, "DB_PATH", path)
    db.init_db()
    yield
    temp_dir.cleanup()


def test_income_and_personal_expense():
    add_income(1_000_000, 1, "Money from Home", "2026-12-01")
    assert account_balance(1) == 1_000_000
    add_expense(50_000, 1, "Food & Dining", "Lunch", "2026-12-01")
    assert account_balance(1) == 950_000


def test_shared_expense_and_settlement():
    add_income(2_000_000, 1, "Money from Home", "2026-12-01")
    add_shared_expense(100_000, 1, "2026-12-01", "Groceries", 1,
                       "Groceries", "equal", {1: 50_000, 2: 50_000})
    assert account_balance(1) == 1_900_000
    assert settlement_summary()["receivable"] == 50_000

    add_settlement(30_000, 2, 1, 1, "2026-12-02")
    assert settlement_summary()["receivable"] == 20_000
    assert account_balance(1) == 1_930_000


def test_friend_paid_shared_expense():
    add_shared_expense(80_000, 1, "2026-12-01", "Dinner", 2,
                       "Food & Dining", "equal", {1: 40_000, 2: 40_000})
    assert settlement_summary()["payable"] == 40_000


def test_unequal_split():
    add_income(1_000_000, 1, "Money from Home", "2026-12-01")
    add_shared_expense(60_000, 1, "2026-12-01", "Cab", 1,
                       "Transportation", "unequal", {1: 40_000, 2: 20_000})
    assert account_balance(1) == 940_000
    assert settlement_summary()["receivable"] == 20_000


def test_internal_transfer():
    add_income(1_000_000, 1, "Money from Home", "2026-12-01")
    transfer_money(200_000, 1, 3, "2026-12-01")
    assert account_balance(1) == 800_000
    assert account_balance(3) == 200_000
    assert total_available_balance() == 1_000_000
