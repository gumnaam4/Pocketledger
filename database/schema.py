SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS application_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS participants (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL DEFAULT 'personal',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS accounts (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    account_type TEXT NOT NULL,
    opening_balance_paise INTEGER NOT NULL DEFAULT 0,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    parent_name TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL DEFAULT 'expense',
    UNIQUE(name, parent_name, kind)
);

CREATE TABLE IF NOT EXISTS transactions (
    id INTEGER PRIMARY KEY,
    transaction_type TEXT NOT NULL,
    title TEXT NOT NULL,
    amount_paise INTEGER NOT NULL CHECK(amount_paise > 0),
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    category TEXT NOT NULL DEFAULT '',
    subcategory TEXT NOT NULL DEFAULT '',
    payment_method TEXT NOT NULL DEFAULT 'UPI',
    transaction_date TEXT NOT NULL,
    transaction_time TEXT NOT NULL DEFAULT '',
    paid_by_participant_id INTEGER REFERENCES participants(id),
    expense_type TEXT NOT NULL DEFAULT 'personal',
    description TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    transfer_account_id INTEGER REFERENCES accounts(id),
    recurring_expense_id INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shared_expenses (
    id INTEGER PRIMARY KEY,
    transaction_id INTEGER NOT NULL UNIQUE REFERENCES transactions(id) ON DELETE CASCADE,
    paid_by_participant_id INTEGER NOT NULL REFERENCES participants(id),
    split_type TEXT NOT NULL,
    total_amount_paise INTEGER NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS expense_splits (
    id INTEGER PRIMARY KEY,
    shared_expense_id INTEGER NOT NULL REFERENCES shared_expenses(id) ON DELETE CASCADE,
    participant_id INTEGER NOT NULL REFERENCES participants(id),
    share_paise INTEGER NOT NULL CHECK(share_paise >= 0),
    UNIQUE(shared_expense_id, participant_id)
);

CREATE TABLE IF NOT EXISTS settlements (
    id INTEGER PRIMARY KEY,
    settlement_date TEXT NOT NULL,
    amount_paise INTEGER NOT NULL CHECK(amount_paise > 0),
    paid_by_participant_id INTEGER NOT NULL REFERENCES participants(id),
    received_by_participant_id INTEGER NOT NULL REFERENCES participants(id),
    account_id INTEGER NOT NULL REFERENCES accounts(id),
    payment_method TEXT NOT NULL DEFAULT 'UPI',
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS budgets (
    id INTEGER PRIMARY KEY,
    month TEXT NOT NULL,
    category TEXT NOT NULL,
    allocated_paise INTEGER NOT NULL CHECK(allocated_paise >= 0),
    UNIQUE(month, category)
);

CREATE TABLE IF NOT EXISTS recurring_expenses (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    amount_paise INTEGER NOT NULL CHECK(amount_paise > 0),
    category TEXT NOT NULL,
    subcategory TEXT NOT NULL DEFAULT '',
    account_id INTEGER REFERENCES accounts(id),
    payment_method TEXT NOT NULL DEFAULT 'UPI',
    frequency TEXT NOT NULL,
    next_due_date TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS internship_settings (
    id INTEGER PRIMARY KEY CHECK(id = 1),
    company TEXT NOT NULL DEFAULT '',
    start_date TEXT NOT NULL DEFAULT '',
    end_date TEXT NOT NULL DEFAULT '',
    monthly_stipend_paise INTEGER NOT NULL DEFAULT 0,
    expected_home_paise INTEGER NOT NULL DEFAULT 0,
    rent_paise INTEGER NOT NULL DEFAULT 0,
    electricity_paise INTEGER NOT NULL DEFAULT 0,
    other_recurring_paise INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER,
    details TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS report_history (
    id INTEGER PRIMARY KEY,
    report_name TEXT NOT NULL,
    report_type TEXT NOT NULL,
    generation_date TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    file_path TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(transaction_date);
CREATE INDEX IF NOT EXISTS idx_transactions_account ON transactions(account_id);
CREATE INDEX IF NOT EXISTS idx_transactions_type ON transactions(transaction_type);
CREATE INDEX IF NOT EXISTS idx_shared_paid_by ON shared_expenses(paid_by_participant_id);
CREATE INDEX IF NOT EXISTS idx_settlements_date ON settlements(settlement_date);
"""
