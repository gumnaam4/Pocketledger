import importlib.util
import unittest
from pathlib import Path


module_path = Path(__file__).parents[1] / "assets" / "finance.py"
spec = importlib.util.spec_from_file_location("pocketledger_finance", module_path)
finance = importlib.util.module_from_spec(spec)
spec.loader.exec_module(finance)


class FinanceCalculationTests(unittest.TestCase):
    def setUp(self):
        self.state = {
            "accounts": [
                {"id": "bank", "name": "Bank", "type": "Bank", "opening_balance_paise": 100_000},
                {"id": "cash", "name": "Cash", "type": "Cash", "opening_balance_paise": 0},
            ],
            "transactions": [],
            "budgets": {},
        }

    def test_income_expense_and_balance(self):
        self.state["transactions"] = [
            {"type": "income", "amount_paise": 50_000, "account_id": "bank", "date": "2026-12-01"},
            {"type": "expense", "amount_paise": 5_000, "account_id": "bank", "date": "2026-12-01", "category": "Food"},
        ]
        result = finance.dashboard_summary(self.state)
        self.assertEqual(result["total_balance_paise"], 145_000)
        self.assertEqual(result["income_paise"], 50_000)
        self.assertEqual(result["expense_paise"], 5_000)

    def test_transfer_preserves_total_balance(self):
        self.state["transactions"] = [{
            "type": "transfer", "amount_paise": 25_000,
            "account_id": "bank", "target_account_id": "cash", "date": "2026-12-01",
        }]
        result = finance.dashboard_summary(self.state)
        self.assertEqual(result["total_balance_paise"], 100_000)
        self.assertEqual(result["accounts"][0]["balance_paise"], 75_000)
        self.assertEqual(result["accounts"][1]["balance_paise"], 25_000)

    def test_shared_expense_and_partial_settlement(self):
        self.state["transactions"] = [
            {
                "type": "shared", "amount_paise": 10_000, "account_id": "bank",
                "date": "2026-12-01", "paid_by": "me",
                "my_share_paise": 5_000, "friend_share_paise": 5_000,
            },
            {
                "type": "settlement_in", "amount_paise": 2_000, "account_id": "bank",
                "date": "2026-12-02",
            },
        ]
        result = finance.dashboard_summary(self.state)
        self.assertEqual(result["total_balance_paise"], 92_000)
        self.assertEqual(result["personal_expense_paise"], 5_000)
        self.assertEqual(result["receivable_paise"], 3_000)
        self.assertEqual(result["income_paise"], 0)
        self.assertEqual(result["expense_paise"], 10_000)

    def test_custom_split_must_reconcile(self):
        self.state["transactions"] = [{
            "type": "shared", "amount_paise": 10_000, "account_id": "bank",
            "date": "2026-12-01", "paid_by": "me",
            "my_share_paise": 6_000, "friend_share_paise": 3_000,
        }]
        with self.assertRaisesRegex(ValueError, "must equal the total"):
            finance.dashboard_summary(self.state)

    def test_friend_paid_share_and_settlement_out(self):
        self.state["transactions"] = [
            {
                "type": "shared", "amount_paise": 40_000, "account_id": "bank",
                "date": "2026-12-01", "paid_by": "friend",
                "my_share_paise": 20_000, "friend_share_paise": 20_000,
            },
            {
                "type": "settlement_out", "amount_paise": 5_000,
                "account_id": "bank", "date": "2026-12-02",
            },
        ]
        result = finance.dashboard_summary(self.state)
        self.assertEqual(result["total_balance_paise"], 95_000)
        self.assertEqual(result["personal_expense_paise"], 20_000)
        self.assertEqual(result["payable_paise"], 15_000)
        self.assertEqual(result["income_paise"], 0)
        self.assertEqual(result["expense_paise"], 0)

    def test_budget_counts_share_not_another_persons_portion(self):
        self.state["budgets"] = {"2026-12": {"Food & Dining": 30_000, "Total": 50_000}}
        self.state["transactions"] = [{
            "type": "shared", "amount_paise": 40_000, "account_id": "bank",
            "date": "2026-12-01", "paid_by": "friend",
            "my_share_paise": 20_000, "friend_share_paise": 20_000,
            "category": "Food & Dining",
        }]
        status = {row["category"]: row for row in finance.budget_status(self.state, "2026-12")}
        self.assertEqual(status["Food & Dining"]["spent_paise"], 20_000)
        self.assertEqual(status["Total"]["spent_paise"], 20_000)


if __name__ == "__main__":
    unittest.main()
