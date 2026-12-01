import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import date, timedelta, datetime

from database.db import init_db, connect
from services.balance_service import all_account_balances, total_available_balance
from services.transaction_service import (
    add_income, add_expense, transfer_money, get_transactions, delete_transaction
)
from services.shared_expense_service import add_shared_expense, settlement_summary
from services.settlement_service import add_settlement
from services.budget_service import set_budget, budget_status
from services.analytics_service import summary, category_totals
from services.backup_service import create_backup, restore_backup, validate_database
from services.report_service import save_report_history
from utils.formatting import rupees_to_paise, format_inr
from utils.pdf_generator import generate_pdf
from utils.excel_export import export_excel
from config import REPORT_DIR

st.set_page_config(page_title="PocketLedger", page_icon="PL", layout="wide")

init_db()
if "startup_backup_created" not in st.session_state:
    create_backup("startup")
    st.session_state["startup_backup_created"] = True

with open("assets/styles.css", "r", encoding="utf-8") as css_file:
    st.markdown(f"<style>{css_file.read()}</style>", unsafe_allow_html=True)

def setting(key: str, default: str = "") -> str:
    conn = connect()
    try:
        row = conn.execute("SELECT value FROM application_settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else default
    finally:
        conn.close()

def set_setting(key: str, value: str) -> None:
    conn = connect()
    try:
        conn.execute(
            "INSERT INTO application_settings(key,value) VALUES (?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, str(value)),
        )
        conn.commit()
    finally:
        conn.close()

def accounts_df():
    return pd.DataFrame(all_account_balances())

def account_options():
    rows = all_account_balances()
    return {f"{row['name']} ({format_inr(row['balance_paise'])})": row["id"] for row in rows}

def participants():
    conn = connect()
    try:
        return [dict(row) for row in conn.execute("SELECT * FROM participants WHERE is_active=1 ORDER BY id")]
    finally:
        conn.close()

def card(title, value, subtitle="", tone=""):
    st.markdown(
        f'<div class="pl-card {tone}"><div class="pl-card-title">{title}</div>'
        f'<div class="pl-card-value">{value}</div><div class="pl-card-sub">{subtitle}</div></div>',
        unsafe_allow_html=True,
    )

def metric_row(items):
    cols = st.columns(len(items))
    for col, item in zip(cols, items):
        with col:
            card(*item)

def date_range_picker(key):
    choice = st.selectbox("Period", ["Today", "Yesterday", "This week", "This month",
                                     "Last month", "Custom"], key=f"{key}_period")
    today = date.today()
    if choice == "Today":
        return today.isoformat(), today.isoformat()
    if choice == "Yesterday":
        value = today - timedelta(days=1)
        return value.isoformat(), value.isoformat()
    if choice == "This week":
        start = today - timedelta(days=today.weekday())
        return start.isoformat(), today.isoformat()
    if choice == "This month":
        return today.replace(day=1).isoformat(), today.isoformat()
    if choice == "Last month":
        first_this = today.replace(day=1)
        last = first_this - timedelta(days=1)
        return last.replace(day=1).isoformat(), last.isoformat()
    c1, c2 = st.columns(2)
    start = c1.date_input("Start date", today.replace(day=1), key=f"{key}_start")
    end = c2.date_input("End date", today, key=f"{key}_end")
    return start.isoformat(), end.isoformat()

with st.sidebar:
    st.markdown('<div class="brand"><span>PocketLedger</span><small>Your Money. Your Control.</small></div>',
                unsafe_allow_html=True)
    page = st.radio(
        "Navigation",
        ["Overview", "Transactions", "Add Money", "Add Expense", "Accounts & Wallets",
         "Shared Expenses", "Settlements", "Budgets", "Internship Tracker",
         "Recurring Expenses", "Analytics", "Documents & Statements", "Settings"],
        label_visibility="collapsed",
    )
    st.caption("Local-first · Offline · INR")

if page == "Overview":
    st.title("Overview")
    with st.expander("Quick add income or expense", expanded=False):
        conn = connect()
        try:
            expense_categories = [
                row["name"] for row in conn.execute(
                    "SELECT DISTINCT name FROM categories WHERE kind='expense' ORDER BY name"
                )
            ]
        finally:
            conn.close()
        quick_accounts = account_options()
        with st.form("quick_transaction_form", clear_on_submit=True):
            quick_type = st.selectbox("Record", ["Expense", "Money received"])
            quick_category_options = expense_categories if quick_type == "Expense" else [
                "Money from Home", "Internship Stipend", "Money Received from Friend",
                "Refund", "Other Income",
            ]
            quick_cols = st.columns(2)
            quick_amount = quick_cols[0].number_input(
                "Amount (₹)", min_value=0.01, step=50.0,
                help="Enter the amount in rupees.",
            )
            quick_title = quick_cols[1].text_input("What was it for?")
            quick_cols = st.columns(2)
            quick_category = quick_cols[0].selectbox("Category or source", quick_category_options)
            quick_account = quick_cols[1].selectbox("Account", list(quick_accounts))
            quick_cols = st.columns(2)
            quick_date = quick_cols[0].date_input("Date", date.today())
            quick_method = quick_cols[1].selectbox(
                "Payment method", ["UPI", "Cash", "Bank transfer", "Card", "Other"]
            )
            quick_saved = st.form_submit_button("Save transaction", use_container_width=True)
        if quick_saved:
            amount_paise = rupees_to_paise(quick_amount)
            if quick_type == "Expense":
                add_expense(
                    amount_paise, quick_accounts[quick_account], quick_category, "",
                    quick_date.isoformat(), title=quick_title or quick_category,
                    payment_method=quick_method, expense_type="personal",
                )
            else:
                add_income(
                    amount_paise, quick_accounts[quick_account], quick_category,
                    quick_date.isoformat(), payment_method=quick_method,
                    title=quick_title or quick_category,
                )
            st.success(f"{quick_type} saved.")

    start, end = date_range_picker("overview")
    data = summary(start, end)
    settlement = settlement_summary()
    now_month = date.today().strftime("%Y-%m")
    monthly_expense = data["expense_paise"]
    monthly_income = data["income_paise"]
    remaining_budget = sum(row["remaining_paise"] for row in budget_status(now_month))
    metric_row([
        ("Total Available Balance", format_inr(total_available_balance()), "Across active accounts", "green"),
        ("Total Money Received", format_inr(monthly_income), "Within selected period", "green"),
        ("Total Money Spent", format_inr(monthly_expense), "Within selected period", "red"),
        ("Personal Expenditure", format_inr(data["personal_expense_paise"]), "Actual personal share", ""),
    ])
    metric_row([
        ("Shared Expenses", format_inr(data["shared_expense_paise"]), "Paid shared transactions", ""),
        ("Amount Receivable", format_inr(settlement["receivable"]), "Friend owes you", "green"),
        ("Amount Payable", format_inr(settlement["payable"]), "You owe friend", "red"),
        ("Remaining Budget", format_inr(max(remaining_budget, 0)), "Current month", ""),
    ])
    left, right = st.columns([2, 1])
    with left:
        st.subheader("Recent transactions")
        tx = get_transactions(limit=10)
        if tx:
            st.dataframe(pd.DataFrame(tx)[["transaction_date","title","category","transaction_type","amount_paise","account_name"]],
                         use_container_width=True, hide_index=True)
        else:
            st.info("No transactions yet.")
    with right:
        st.subheader("Current accounts")
        balances = all_account_balances()
        for account in balances:
            card(account["name"], format_inr(account["balance_paise"]), account["account_type"])
        totals = pd.DataFrame(category_totals(start, end))
        if not totals.empty:
            st.subheader("Category-wise expenditure")
            fig = px.pie(totals, names="category", values="amount", hole=.68)
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                              font_color="#E5E7EB", margin=dict(l=10,r=10,t=10,b=10))
            st.plotly_chart(fig, use_container_width=True)

elif page == "Transactions":
    st.title("Transactions")
    tx = get_transactions(limit=1000)
    if tx:
        df = pd.DataFrame(tx)
        c1, c2 = st.columns([3, 1])
        c1.dataframe(df[["id","transaction_date","title","category","transaction_type","expense_type","payment_method","amount_paise","account_name"]],
                     use_container_width=True, hide_index=True)
        delete_id = c2.number_input("Transaction ID", min_value=1, step=1)
        if c2.button("Delete transaction", type="secondary"):
            delete_transaction(int(delete_id))
            st.success("Transaction deleted.")
            st.rerun()
    else:
        st.info("No transactions recorded.")

elif page == "Add Money":
    st.title("Add Money")
    with st.form("income_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        amount = c1.number_input("Amount (₹)", min_value=0.01, step=100.0)
        source = c2.selectbox("Source", [
            "Money from Home", "Internship Stipend", "Money Received from Friend", "Refund", "Other Income"
        ])
        account_map = account_options()
        destination = c3.selectbox("Destination account", list(account_map))
        c4, c5 = st.columns(2)
        income_date = c4.date_input("Date", date.today())
        method = c5.selectbox("Payment method", ["UPI", "Bank transfer", "Cash", "Card", "Other"])
        title = st.text_input("Title")
        description = st.text_area("Description")
        notes = st.text_area("Notes")
        submitted = st.form_submit_button("Add money", use_container_width=True)
    if submitted:
        add_income(rupees_to_paise(amount), account_map[destination], source,
                   income_date.isoformat(), method, title, description, notes)
        st.success("Money added and saved.")

elif page == "Add Expense":
    st.title("Add Expense")
    conn = connect()
    try:
        cats = conn.execute("SELECT DISTINCT name FROM categories WHERE kind='expense'").fetchall()
    finally:
        conn.close()
    with st.form("expense_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        title = c1.text_input("Expense title")
        amount = c2.number_input("Amount (₹)", min_value=0.01, step=50.0)
        expense_date = c3.date_input("Date", date.today())
        c1, c2, c3 = st.columns(3)
        category = c1.selectbox("Category", [row["name"] for row in cats])
        subcategory = c2.text_input("Subcategory")
        expense_type = c3.selectbox("Expense type", ["Personal", "Shared", "Reimbursable"])
        c1, c2, c3 = st.columns(3)
        account_map = account_options()
        account = c1.selectbox("Account used", list(account_map))
        method = c2.selectbox("Payment method", ["UPI", "Cash", "Debit card", "Credit card", "Bank transfer"])
        time_value = c3.time_input("Time", datetime.now().time())
        description = st.text_area("Description")
        notes = st.text_area("Notes")
        submitted = st.form_submit_button("Save expense", use_container_width=True)
    if submitted:
        add_expense(rupees_to_paise(amount), account_map[account], category, subcategory,
                    expense_date.isoformat(), time_value.strftime("%H:%M"), title, method,
                    expense_type.lower(), 1, description, notes)
        st.success("Expense saved.")

elif page == "Accounts & Wallets":
    st.title("Accounts & Wallets")
    left, right = st.columns([1, 2])
    with left:
        st.subheader("Create account")
        with st.form("account_form", clear_on_submit=True):
            name = st.text_input("Account name")
            account_type = st.selectbox("Account type", ["Bank", "UPI", "Cash", "Other"])
            opening = st.number_input("Opening balance (₹)", min_value=0.0, step=100.0)
            description = st.text_area("Description")
            if st.form_submit_button("Create account"):
                conn = connect()
                try:
                    conn.execute(
                        "INSERT INTO accounts(name,account_type,opening_balance_paise,description,created_at)"
                        " VALUES (?,?,?,?,?)",
                        (name, account_type, rupees_to_paise(opening), description, datetime.now().isoformat()),
                    )
                    conn.commit()
                    st.success("Account created.")
                except Exception as exc:
                    st.error(str(exc))
                finally:
                    conn.close()
    with right:
        st.subheader("Balances")
        accounts = all_account_balances()
        if accounts:
            st.dataframe(pd.DataFrame(accounts)[["name","account_type","opening_balance_paise","balance_paise"]],
                         use_container_width=True, hide_index=True)
        st.subheader("Internal transfer")
        if len(accounts) >= 2:
            with st.form("transfer_form", clear_on_submit=True):
                account_map = account_options()
                source = st.selectbox("From", list(account_map), key="transfer_source")
                destination = st.selectbox("To", list(account_map), key="transfer_destination")
                amount = st.number_input("Amount (₹)", min_value=0.01, step=100.0)
                transfer_date = st.date_input("Date", date.today())
                notes = st.text_area("Notes")
                if st.form_submit_button("Transfer"):
                    try:
                        transfer_money(rupees_to_paise(amount), account_map[source],
                                       account_map[destination], transfer_date.isoformat(), notes)
                        st.success("Transfer completed.")
                    except Exception as exc:
                        st.error(str(exc))

elif page == "Shared Expenses":
    st.title("Shared Expenses")
    parts = participants()
    names = {row["name"]: row["id"] for row in parts}
    with st.form("shared_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        title = c1.text_input("Expense title")
        amount = c2.number_input("Total amount (₹)", min_value=0.01, step=50.0)
        expense_date = c3.date_input("Date", date.today())
        c1, c2, c3 = st.columns(3)
        paid_name = c1.selectbox("Paid by", list(names))
        split = c2.selectbox("Split type", ["Equal", "Unequal", "Custom", "Individual"])
        category = c3.text_input("Category", "Food & Dining")
        c1, c2 = st.columns(2)
        account_map = account_options()
        account_name = c1.selectbox("Account", list(account_map))
        method = c2.selectbox("Payment method", ["UPI", "Cash", "Card", "Bank transfer"])
        paise = rupees_to_paise(amount)
        if split == "Equal":
            shares = {1: paise // 2 + paise % 2, 2: paise // 2}
        elif split == "Individual":
            selected = st.selectbox("Beneficiary", list(names))
            shares = {names[selected]: paise}
        else:
            c1, c2 = st.columns(2)
            my_share = c1.number_input("My share (₹)", min_value=0.0, step=10.0)
            friend_share = c2.number_input("Friend's share (₹)", min_value=0.0, step=10.0)
            shares = {1: rupees_to_paise(my_share), 2: rupees_to_paise(friend_share)}
        notes = st.text_area("Notes")
        if st.form_submit_button("Save shared expense", use_container_width=True):
            try:
                add_shared_expense(paise, account_map[account_name], expense_date.isoformat(), title,
                                   names[paid_name], category, split.lower(), shares, method, "", notes)
                st.success("Shared expense saved.")
            except Exception as exc:
                st.error(str(exc))
    settlement = settlement_summary()
    metric_row([
        ("Friend owes me", format_inr(settlement["receivable"]), "", "green"),
        ("I owe friend", format_inr(settlement["payable"]), "", "red"),
    ])

elif page == "Settlements":
    st.title("Settlements")
    settlement = settlement_summary()
    metric_row([
        ("Amount receivable", format_inr(settlement["receivable"]), "", "green"),
        ("Amount payable", format_inr(settlement["payable"]), "", "red"),
        ("Net settlement", format_inr(settlement["net"]), "Positive: receive · Negative: pay",
         "green" if settlement["net"] >= 0 else "red"),
    ])
    with st.form("settlement_form", clear_on_submit=True):
        c1, c2, c3 = st.columns(3)
        direction = c1.selectbox("Settlement direction", ["Friend pays me", "I pay friend"])
        amount = c2.number_input("Amount (₹)", min_value=0.01, step=100.0)
        settlement_date = c3.date_input("Date", date.today())
        c1, c2 = st.columns(2)
        account_map = account_options()
        account = c1.selectbox("Account", list(account_map))
        method = c2.selectbox("Payment method", ["UPI", "Cash", "Bank transfer", "Card"])
        notes = st.text_area("Notes")
        if st.form_submit_button("Record settlement", use_container_width=True):
            if direction == "Friend pays me":
                paid_by, received_by = 2, 1
            else:
                paid_by, received_by = 1, 2
            add_settlement(rupees_to_paise(amount), paid_by, received_by,
                           account_map[account], settlement_date.isoformat(), method, notes)
            st.success("Settlement recorded.")
    conn = connect()
    try:
        rows = [dict(row) for row in conn.execute(
            "SELECT s.*, p1.name AS paid_name, p2.name AS received_name, a.name AS account_name "
            "FROM settlements s JOIN participants p1 ON p1.id=s.paid_by_participant_id "
            "JOIN participants p2 ON p2.id=s.received_by_participant_id "
            "JOIN accounts a ON a.id=s.account_id ORDER BY settlement_date DESC"
        )]
    finally:
        conn.close()
    if rows:
        st.subheader("Settlement history")
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

elif page == "Budgets":
    st.title("Budgets")
    selected_month = st.text_input("Month (YYYY-MM)", date.today().strftime("%Y-%m"))
    categories = ["Total","Food & Dining","Accommodation","Transportation","Groceries","Personal","Entertainment","Other"]
    with st.form("budget_form", clear_on_submit=True):
        category = st.selectbox("Category", categories)
        amount = st.number_input("Monthly allocated amount (₹)", min_value=0.0, step=500.0)
        if st.form_submit_button("Save budget"):
            set_budget(selected_month, category, rupees_to_paise(amount))
            st.success("Budget saved.")
    status = budget_status(selected_month)
    for row in status:
        st.markdown(f"**{row['category']}**")
        st.progress(min(max(row["percentage"] / 100, 0), 1.0))
        c1, c2, c3 = st.columns(3)
        c1.caption(f"Allocated: {format_inr(row['allocated_paise'])}")
        c2.caption(f"Spent: {format_inr(row['spent_paise'])}")
        c3.caption(f"Remaining: {format_inr(row['remaining_paise'])}")
        if row["percentage"] >= 100:
            st.error("Budget exceeded")
        elif row["percentage"] >= 90:
            st.warning("Critical: 90% consumed")
        elif row["percentage"] >= 70:
            st.warning("Warning: 70% consumed")

elif page == "Internship Tracker":
    st.title("Internship Tracker")
    conn = connect()
    try:
        row = conn.execute("SELECT * FROM internship_settings WHERE id=1").fetchone()
    finally:
        conn.close()
    with st.form("internship_form"):
        c1, c2, c3 = st.columns(3)
        company = c1.text_input("Company", row["company"] if row else "")
        start = c2.date_input("Start date", date.fromisoformat(row["start_date"]) if row and row["start_date"] else date.today())
        end = c3.date_input("End date", date.fromisoformat(row["end_date"]) if row and row["end_date"] else date.today())
        c1,c2,c3,c4,c5 = st.columns(5)
        stipend = c1.number_input("Monthly stipend (₹)", min_value=0.0, value=row["monthly_stipend_paise"]/100)
        home = c2.number_input("Expected from home (₹)", min_value=0.0, value=row["expected_home_paise"]/100)
        rent = c3.number_input("Rent (₹)", min_value=0.0, value=row["rent_paise"]/100)
        electricity = c4.number_input("Electricity (₹)", min_value=0.0, value=row["electricity_paise"]/100)
        other = c5.number_input("Other recurring (₹)", min_value=0.0, value=row["other_recurring_paise"]/100)
        if st.form_submit_button("Save assumptions"):
            conn = connect()
            try:
                conn.execute(
                    "UPDATE internship_settings SET company=?,start_date=?,end_date=?,monthly_stipend_paise=?,"
                    "expected_home_paise=?,rent_paise=?,electricity_paise=?,other_recurring_paise=? WHERE id=1",
                    (company,start.isoformat(),end.isoformat(),rupees_to_paise(stipend),
                     rupees_to_paise(home),rupees_to_paise(rent),
                     rupees_to_paise(electricity),rupees_to_paise(other)),
                )
                conn.commit()
                st.success("Internship assumptions saved.")
            finally:
                conn.close()
    if row:
        start_date = date.fromisoformat(row["start_date"]) if row["start_date"] else date.today()
        end_date = date.fromisoformat(row["end_date"]) if row["end_date"] else date.today()
        duration = max((end_date-start_date).days+1, 1)
        elapsed = min(max((date.today()-start_date).days+1, 0), duration)
        remaining = max(duration-elapsed, 0)
        summary_data = summary(start_date.isoformat(), end_date.isoformat())
        metric_row([
            ("Duration", f"{duration} days", "", ""),
            ("Days completed", str(elapsed), "", ""),
            ("Days remaining", str(remaining), "", ""),
            ("Actual expenditure", format_inr(summary_data["expense_paise"]), "", "red"),
        ])

elif page == "Recurring Expenses":
    st.title("Recurring Expenses")
    account_map = account_options()
    with st.form("recurring_form", clear_on_submit=True):
        c1,c2,c3 = st.columns(3)
        title = c1.text_input("Title")
        amount = c2.number_input("Expected amount (₹)", min_value=0.01, step=100.0)
        due = c3.date_input("Next due date", date.today())
        c1,c2,c3 = st.columns(3)
        frequency = c1.selectbox("Frequency", ["Daily","Weekly","Monthly"])
        category = c2.text_input("Category", "Accommodation")
        account_name = c3.selectbox("Account", list(account_map))
        notes = st.text_area("Notes")
        if st.form_submit_button("Add recurring expense"):
            conn = connect()
            try:
                conn.execute(
                    "INSERT INTO recurring_expenses(title,amount_paise,category,account_id,payment_method,"
                    "frequency,next_due_date,notes,created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                    (title,rupees_to_paise(amount),category,account_map[account_name],"UPI",
                     frequency,due.isoformat(),notes,datetime.now().isoformat()),
                )
                conn.commit()
                st.success("Recurring expense scheduled.")
            finally:
                conn.close()
    conn = connect()
    try:
        recurring = [dict(row) for row in conn.execute(
            "SELECT r.*, a.name AS account_name FROM recurring_expenses r LEFT JOIN accounts a ON a.id=r.account_id "
            "WHERE r.is_active=1 ORDER BY r.next_due_date"
        )]
    finally:
        conn.close()
    if recurring:
        st.subheader("Upcoming expenses")
        st.dataframe(pd.DataFrame(recurring), use_container_width=True, hide_index=True)
        selected = st.selectbox("Mark paid", [f"{row['id']} · {row['title']}" for row in recurring])
        if st.button("Mark selected expense as paid"):
            row = next(row for row in recurring if f"{row['id']} · {row['title']}" == selected)
            add_expense(row["amount_paise"], row["account_id"], row["category"], row["subcategory"],
                        row["next_due_date"], "", row["title"], row["payment_method"],
                        "personal", 1, "", "Paid recurring expense")
            delta = {"Daily":1,"Weekly":7,"Monthly":31}[row["frequency"]]
            next_due = date.fromisoformat(row["next_due_date"]) + timedelta(days=delta)
            conn = connect()
            try:
                conn.execute("UPDATE recurring_expenses SET next_due_date=? WHERE id=?",
                             (next_due.isoformat(), row["id"]))
                conn.commit()
            finally:
                conn.close()
            st.success("Recurring payment recorded once.")
            st.rerun()

elif page == "Analytics":
    st.title("Analytics")
    start, end = date_range_picker("analytics")
    totals = pd.DataFrame(category_totals(start, end))
    tx = pd.DataFrame(get_transactions(start, end, 5000))
    c1, c2 = st.columns(2)
    if not totals.empty:
        fig = px.pie(totals, names="category", values="amount", hole=.65,
                       title="Category-wise expenditure")
        fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                          font_color="#E5E7EB")
        c1.plotly_chart(fig, use_container_width=True)
    if not tx.empty:
        expense = tx[tx["transaction_type"]=="expense"].copy()
        if not expense.empty:
            expense["date"] = pd.to_datetime(expense["transaction_date"])
            daily = expense.groupby("date")["amount_paise"].sum().reset_index()
            fig = px.line(daily, x="date", y="amount_paise", title="Daily expense trend")
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                              font_color="#E5E7EB")
            c2.plotly_chart(fig, use_container_width=True)
        method = expense.groupby("payment_method")["amount_paise"].sum().reset_index() if not expense.empty else pd.DataFrame()
        if not method.empty:
            fig = px.pie(method, names="payment_method", values="amount_paise",
                         title="Payment method distribution", hole=.55)
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                              font_color="#E5E7EB")
            st.plotly_chart(fig, use_container_width=True)
    if tx.empty:
        st.info("Add transactions to populate analytics.")

elif page == "Documents & Statements":
    st.title("Documents & Statements")
    report_type = st.selectbox("Report type", [
        "Complete Financial Statement", "Monthly Expense Statement", "Income Statement",
        "Shared Expense Statement", "Settlement Statement", "Internship Financial Summary",
        "Category-wise Expense Report", "Custom Date Range Statement", "Account-wise Statement",
        "Budget Utilisation Report",
    ])
    c1, c2 = st.columns(2)
    period_start = c1.date_input("Start date", date.today().replace(day=1), key="report_start")
    period_end = c2.date_input("End date", date.today(), key="report_end")
    include_details = st.checkbox("Include transaction details", True)
    include_settlements = st.checkbox("Include settlement details", True)
    if st.button("Generate PDF", type="primary"):
        tx = get_transactions(period_start.isoformat(), period_end.isoformat(), 5000)
        data = summary(period_start.isoformat(), period_end.isoformat())
        settlement = settlement_summary()
        data.update({
            "opening_paise": total_available_balance() - data["income_paise"] + data["expense_paise"],
            "closing_paise": total_available_balance(),
            "receivable_paise": settlement["receivable"],
            "payable_paise": settlement["payable"],
        })
        filename = f"PocketLedger_{report_type.replace(' ','_')}_{period_start}_{period_end}.pdf"
        path = generate_pdf(REPORT_DIR / filename, report_type,
                            period_start.isoformat(), period_end.isoformat(),
                            data, tx if include_details else [])
        save_report_history(filename, report_type, period_start.isoformat(),
                            period_end.isoformat(), path)
        with open(path, "rb") as file:
            st.download_button("Download PDF", file.read(),
                               file_name=filename, mime="application/pdf")
        st.success(f"Report generated: {filename}")
    st.subheader("Report history")
    conn = connect()
    try:
        history = [dict(row) for row in conn.execute("SELECT * FROM report_history ORDER BY id DESC")]
    finally:
        conn.close()
    if history:
        st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
    st.subheader("Excel and CSV exports")
    all_tx = get_transactions(limit=10000)
    if all_tx:
        if st.button("Export Excel workbook"):
            path = REPORT_DIR / f"PocketLedger_Export_{date.today().isoformat()}.xlsx"
            export_excel(path, {"Transactions": all_tx, "Summary": [summary()]})
            with open(path, "rb") as file:
                st.download_button("Download Excel", file.read(),
                                   file_name=path.name,
                                   mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

elif page == "Settings":
    st.title("Settings")
    user_name = st.text_input("Your name", setting("user_name", "Me"))
    friend_name = st.text_input("Friend's name", setting("friend_name", "Friend"))
    currency = st.text_input("Currency", setting("currency", "INR"))
    theme = st.selectbox("Theme", ["Dark", "Light"], index=0 if setting("theme","dark")=="dark" else 1)
    pin = st.text_input("Optional PIN/password", setting("pin",""), type="password")
    if st.button("Save settings"):
        for key, value in (("user_name",user_name),("friend_name",friend_name),
                           ("currency",currency),("theme",theme.lower()),("pin",pin)):
            set_setting(key, value)
        conn = connect()
        try:
            conn.execute("UPDATE participants SET name=? WHERE id=1", (user_name,))
            conn.execute("UPDATE participants SET name=? WHERE id=2", (friend_name,))
            conn.commit()
        finally:
            conn.close()
        st.success("Settings saved.")
    st.subheader("Local backup")
    c1,c2 = st.columns(2)
    if c1.button("Backup now"):
        path = create_backup("manual")
        st.success(f"Backup created: {path.name}")
    backups = sorted(REPORT_DIR.parent.joinpath("backups").glob("*.db"), reverse=True)
    if backups:
        selected = c2.selectbox("Available backup", [p.name for p in backups])
        if c2.button("Restore selected backup"):
            path = next(p for p in backups if p.name == selected)
            restore_backup(path)
            st.success("Backup restored. Restart if balances appear stale.")
    st.caption("Open balances and all financial records are stored locally in data/pocketledger.db.")
