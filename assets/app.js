import { loadPyodide } from "https://cdn.jsdelivr.net/pyodide/v0.28.3/full/pyodide.mjs";

const STORAGE_KEY = "pocketledger.static.v1";
const main = document.querySelector("#main-content");
const navigation = document.querySelector("#navigation");
const sidebar = document.querySelector("#sidebar");
const menuToggle = document.querySelector("#menu-toggle");
const backdrop = document.querySelector("#sidebar-backdrop");
const toastRegion = document.querySelector("#toast-region");
const today = localDate();
const navItems = [
  ["Overview", "⌂"],
  ["Transactions", "↕"],
  ["Add Expense", "−"],
  ["Add Money", "+"],
  ["Accounts & Wallets", "▣"],
  ["Shared & Settlements", "⇄"],
  ["Budgets", "◷"],
  ["Internship Tracker", "◫"],
  ["Recurring Expenses", "⟳"],
  ["Analytics", "▤"],
  ["Settings", "⚙"],
];
const expenseCategories = [
  "Food & Dining", "Accommodation", "Transportation", "Groceries",
  "Personal", "Entertainment", "Other",
];
const incomeCategories = [
  "Money from Home", "Internship Stipend", "Money Received from Friend",
  "Refund", "Other Income",
];

let state;
let currentPage = "Overview";
let pyodide;
let toastTimer;

function initialState() {
  return {
    version: 1,
    settings: { user_name: "Me", friend_name: "Friend", currency: "INR", app_icon_url: "" },
    accounts: [
      { id: "bank-main", name: "Main Bank Account", type: "Bank", opening_balance_paise: 0 },
      { id: "upi", name: "UPI", type: "UPI", opening_balance_paise: 0 },
      { id: "cash", name: "Cash", type: "Cash", opening_balance_paise: 0 },
      { id: "other", name: "Other Account", type: "Other", opening_balance_paise: 0 },
    ],
    transactions: [],
    budgets: {},
    recurring: [],
    internship: {
      company: "", start_date: today, end_date: today, monthly_stipend_paise: 0,
      expected_home_paise: 0, rent_paise: 0, electricity_paise: 0, other_recurring_paise: 0,
    },
  };
}

function localDate(date = new Date()) {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
}

function loadState() {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (!saved) return initialState();
  const loaded = JSON.parse(saved);
  if (!loaded || loaded.version !== 1 || !Array.isArray(loaded.accounts) ||
      !Array.isArray(loaded.transactions)) {
    throw new Error("Saved browser data has an unsupported format. It was not overwritten.");
  }
  const defaults = initialState();
  return {
    ...defaults,
    ...loaded,
    settings: { ...defaults.settings, ...loaded.settings },
    internship: { ...defaults.internship, ...loaded.internship },
    budgets: loaded.budgets || {},
    recurring: loaded.recurring || [],
  };
}

function persist() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch (error) {
    throw new Error(`Could not save data in this browser: ${error.message}`);
  }
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}

function parsePaise(value) {
  const text = String(value ?? "").trim();
  if (!/^\d+(?:\.\d{1,2})?$/.test(text)) throw new Error("Enter a valid amount in rupees.");
  const [whole, fraction = ""] = text.split(".");
  const amount = Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
  if (!Number.isSafeInteger(amount) || amount <= 0) throw new Error("Amount must be greater than zero.");
  return amount;
}

function formatMoney(paise) {
  return new Intl.NumberFormat("en-IN", {
    style: "currency", currency: state.settings.currency || "INR",
  }).format((Number(paise) || 0) / 100);
}

function accountOptions(selected = "") {
  return state.accounts.map((account) =>
    `<option value="${escapeHtml(account.id)}" ${account.id === selected ? "selected" : ""}>${escapeHtml(account.name)}</option>`
  ).join("");
}

function categoryOptions(list, selected = "") {
  return list.map((category) =>
    `<option value="${escapeHtml(category)}" ${category === selected ? "selected" : ""}>${escapeHtml(category)}</option>`
  ).join("");
}

function getDashboard() {
  const calculate = pyodide.globals.get("dashboard_json");
  try {
    return JSON.parse(calculate(JSON.stringify(state)));
  } finally {
    calculate.destroy();
  }
}

function moneyCard(label, value, note = "", tone = "") {
  return `<article class="metric-card ${tone}">
    <span class="metric-label">${escapeHtml(label)}</span>
    <strong class="metric-value">${formatMoney(value)}</strong>
    <span class="metric-note">${escapeHtml(note)}</span>
  </article>`;
}

function pageHeader(title, description = "") {
  return `<div class="page-heading"><div><p class="eyebrow">POCKETLEDGER</p><h1>${escapeHtml(title)}</h1>
    ${description ? `<p class="page-description">${escapeHtml(description)}</p>` : ""}</div></div>`;
}

function renderOverview(dashboard) {
  const recent = [...state.transactions].sort((a, b) => b.date.localeCompare(a.date)).slice(0, 6);
  const txRows = recent.length ? recent.map((tx) => transactionRow(tx)).join("") :
    `<tr><td colspan="5"><div class="empty-state"><strong>No transactions yet</strong><span>Add income or an expense to get started.</span></div></td></tr>`;
  const accountCards = dashboard.accounts.map((account) =>
    `<div class="account-row"><div><strong>${escapeHtml(account.name)}</strong><small>${escapeHtml(account.type)}</small></div>
      <strong>${formatMoney(account.balance_paise)}</strong></div>`
  ).join("");
  return `${pageHeader(`Good ${greeting()}, ${state.settings.user_name || "there"}`, "Your money at a glance. Balances use only the records you enter.")}
    <details class="quick-entry">
      <summary><span class="quick-entry-icon">+</span><span><strong>Quick add</strong><small>Record money in or out</small></span></summary>
      ${transactionForm("quick", "Record transaction")}
    </details>
    <section class="metric-grid">
      ${moneyCard("Available balance", dashboard.total_balance_paise, "Across your accounts", "positive")}
      ${moneyCard("Money received", dashboard.income_paise, "Recorded income", "positive")}
      ${moneyCard("Money spent", dashboard.expense_paise, "Expenses paid")}
      ${moneyCard("Personal share", dashboard.personal_expense_paise, "Your actual expense share")}
      ${moneyCard("Shared expenses", dashboard.shared_expense_paise, "Full amount paid")}
      ${moneyCard("Friend owes you", dashboard.receivable_paise, "Outstanding receivable", "positive")}
      ${moneyCard("You owe friend", dashboard.payable_paise, "Outstanding payable", "negative")}
      ${moneyCard("Net settlement", dashboard.net_settlement_paise, dashboard.net_settlement_paise >= 0 ? "In your favour" : "You owe", dashboard.net_settlement_paise >= 0 ? "positive" : "negative")}
    </section>
    <div class="content-grid">
      <section class="panel"><div class="panel-heading"><div><h2>Recent activity</h2><p>Your latest saved records</p></div><button class="text-button" data-navigate="Transactions">All transactions</button></div>
        <div class="table-wrap"><table><thead><tr><th>Date</th><th>Title</th><th>Type</th><th>Amount</th><th></th></tr></thead><tbody>${txRows}</tbody></table></div>
      </section>
      <section class="panel"><div class="panel-heading"><div><h2>Your accounts</h2><p>Current recorded balance</p></div></div>
        <div class="account-list">${accountCards}</div><button class="secondary-button full-button" data-navigate="Accounts & Wallets">Manage accounts</button>
      </section>
    </div>`;
}

function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening";
}

function transactionRow(tx) {
  const labels = {
    income: "Income", expense: "Expense", shared: "Shared",
    transfer: "Transfer", settlement_in: "Settlement received", settlement_out: "Settlement paid",
  };
  const isCredit = ["income", "settlement_in", "transfer"].includes(tx.type);
  const prefix = tx.type === "income" || tx.type === "settlement_in" ? "+" :
    tx.type === "expense" || tx.type === "settlement_out" ? "−" : "";
  const amount = tx.type === "transfer" ? formatMoney(tx.amount_paise) :
    `${prefix}${formatMoney(tx.amount_paise)}`;
  return `<tr><td>${escapeHtml(tx.date)}</td><td><strong>${escapeHtml(tx.title || labels[tx.type] || tx.type)}</strong>
      <small>${escapeHtml(tx.category || "")}</small></td>
    <td><span class="type-pill ${isCredit ? "credit" : ""}">${escapeHtml(labels[tx.type] || tx.type)}</span></td>
    <td class="amount-cell">${amount}</td>
    <td><button class="icon-button row-delete" data-delete="${escapeHtml(tx.id)}" aria-label="Delete ${escapeHtml(tx.title || "transaction")}">×</button></td></tr>`;
}

function transactionForm(id, buttonText, forcedType = "") {
  const isIncome = forcedType === "income";
  const typeField = forcedType ? "" : `<label>Record type<select name="recordType" data-record-type>
    <option value="expense">Expense</option><option value="income">Money received</option></select></label>`;
  const categories = isIncome ? incomeCategories : expenseCategories;
  return `<form class="form-card transaction-form" id="${id}-form" data-form-kind="${forcedType || "quick"}">
    ${typeField}
    <div class="form-grid">
      <label>Amount (₹)<input name="amount" type="number" inputmode="decimal" min="0.01" step="0.01" placeholder="0.00" required></label>
      <label>Title<input name="title" type="text" maxlength="80" placeholder="${isIncome ? "e.g. Monthly stipend" : "e.g. Lunch"}" required></label>
      <label>Category or source<select name="category">${categoryOptions(categories)}</select></label>
      <label>Account<select name="accountId" required>${accountOptions()}</select></label>
      <label>Date<input name="date" type="date" value="${today}" required></label>
      <label>Payment method<select name="paymentMethod">
        <option>UPI</option><option>Cash</option><option>Bank transfer</option><option>Card</option><option>Other</option>
      </select></label>
    </div>
    ${!isIncome ? `<label>Expense type<select name="expenseType"><option value="personal">Personal</option><option value="reimbursable">Reimbursable</option></select></label>` : ""}
    <button class="primary-button" type="submit">${escapeHtml(buttonText)}</button>
  </form>`;
}

function renderTransactions() {
  const rows = [...state.transactions].sort((a, b) => b.date.localeCompare(a.date)).map(transactionRow).join("");
  return `${pageHeader("Transactions", "Every entry is stored in this browser only.")}
    <section class="panel"><div class="table-wrap"><table><thead><tr><th>Date</th><th>Title</th><th>Type</th><th>Amount</th><th></th></tr></thead>
      <tbody>${rows || `<tr><td colspan="5"><div class="empty-state"><strong>No transactions yet</strong><span>Your saved activity will appear here.</span></div></td></tr>`}</tbody></table></div></section>`;
}

function renderEntryPage(income) {
  const kind = income ? "income" : "expense";
  return `${pageHeader(income ? "Add money" : "Add expense", income ? "Record money received into an account." : "Record what you spent and which account paid.")}
    ${transactionForm("entry", income ? "Save income" : "Save expense", kind)}`;
}

function renderAccounts(dashboard) {
  const rows = dashboard.accounts.map((account) =>
    `<div class="account-row account-detail"><div><strong>${escapeHtml(account.name)}</strong><small>${escapeHtml(account.type)} · Opening ${formatMoney(account.opening_balance_paise)}</small></div>
      <strong>${formatMoney(account.balance_paise)}</strong></div>`
  ).join("");
  return `${pageHeader("Accounts & wallets", "Balances are calculated from opening amounts and your saved activity.")}
    <section class="panel"><div class="panel-heading"><div><h2>Account balances</h2><p>Total ${formatMoney(dashboard.total_balance_paise)}</p></div></div><div class="account-list">${rows}</div></section>
    <div class="content-grid">
      <section class="panel"><h2>Create account</h2><form id="account-form" class="form-card">
        <label>Account name<input name="name" maxlength="50" required placeholder="e.g. Savings account"></label>
        <div class="form-grid"><label>Account type<select name="type"><option>Bank</option><option>UPI</option><option>Cash</option><option>Other</option></select></label>
          <label>Opening balance (₹)<input name="opening" type="number" inputmode="decimal" min="0" step="0.01" value="0"></label></div>
        <button class="primary-button" type="submit">Create account</button></form></section>
      <section class="panel"><h2>Move money between accounts</h2><form id="transfer-form" class="form-card">
        <div class="form-grid"><label>From<select name="from" required>${accountOptions()}</select></label>
          <label>To<select name="to" required>${accountOptions(state.accounts[1]?.id || state.accounts[0]?.id || "")}</select></label>
          <label>Amount (₹)<input name="amount" type="number" inputmode="decimal" min="0.01" step="0.01" placeholder="0.00" required></label>
          <label>Date<input name="date" type="date" value="${today}" required></label></div>
        <button class="primary-button" type="submit" ${state.accounts.length < 2 ? "disabled" : ""}>Transfer</button></form></section>
    </div>`;
}

function renderShared(dashboard) {
  const own = state.settings.user_name || "Me";
  const friend = state.settings.friend_name || "Friend";
  const sharedRows = [...state.transactions].filter((tx) => tx.type === "shared" ||
    tx.type.startsWith("settlement_")).sort((a, b) => b.date.localeCompare(a.date)).map(transactionRow).join("");
  return `${pageHeader("Shared expenses & settlements", "Record who paid, each person’s share, and money settled.")}
    <section class="metric-grid three">${moneyCard(`${friend} owes you`, dashboard.receivable_paise, "After recorded settlements", "positive")}
      ${moneyCard(`You owe ${friend}`, dashboard.payable_paise, "After recorded settlements", "negative")}
      ${moneyCard("Net settlement", dashboard.net_settlement_paise, dashboard.net_settlement_paise >= 0 ? "To receive" : "To pay")}</section>
    <div class="content-grid">
      <section class="panel"><h2>Add shared expense</h2><form id="shared-form" class="form-card">
        <div class="form-grid"><label>Expense title<input name="title" required maxlength="80" placeholder="e.g. Dinner"></label>
          <label>Total amount (₹)<input name="amount" type="number" inputmode="decimal" min="0.01" step="0.01" placeholder="0.00" required></label>
          <label>Paid by<select name="paidBy"><option value="me">${escapeHtml(own)}</option><option value="friend">${escapeHtml(friend)}</option></select></label>
          <label>Category<input name="category" value="Food & Dining" maxlength="50" required></label>
          <label>Split<select name="split"><option value="equal">Equal split</option><option value="custom">Custom ${escapeHtml(own)} share</option><option value="individual">Entirely ${escapeHtml(own)}</option><option value="individual_friend">Entirely ${escapeHtml(friend)}</option></select></label>
          <label>${escapeHtml(own)}’s share (₹)<input name="myShare" type="number" inputmode="decimal" min="0" step="0.01" value="0.00"></label>
          <label>Account charged<select name="accountId">${accountOptions()}</select></label>
          <label>Date<input name="date" type="date" value="${today}" required></label>
        </div><p class="form-hint">The full bill is charged to your account only when you paid. Shares must add up to the total.</p>
        <button class="primary-button" type="submit">Save shared expense</button></form></section>
      <section class="panel"><h2>Record a settlement</h2><form id="settlement-form" class="form-card">
        <label>Direction<select name="direction"><option value="in">${escapeHtml(friend)} pays you</option><option value="out">You pay ${escapeHtml(friend)}</option></select></label>
        <div class="form-grid"><label>Amount (₹)<input name="amount" type="number" inputmode="decimal" min="0.01" step="0.01" placeholder="0.00" required></label>
          <label>Account<select name="accountId">${accountOptions()}</select></label>
          <label>Date<input name="date" type="date" value="${today}" required></label>
          <label>Payment method<select name="paymentMethod"><option>UPI</option><option>Cash</option><option>Bank transfer</option><option>Other</option></select></label>
        </div><p class="form-hint">Settlements adjust balances and dues; they are not counted as income or spending.</p>
        <button class="primary-button" type="submit">Save settlement</button></form></section>
    </div>
    <section class="panel"><div class="panel-heading"><div><h2>Shared activity</h2><p>Shared expenses and settlement history</p></div></div>
      <div class="table-wrap"><table><thead><tr><th>Date</th><th>Title</th><th>Type</th><th>Amount</th><th></th></tr></thead>
      <tbody>${sharedRows || `<tr><td colspan="5"><div class="empty-state"><strong>No shared activity</strong><span>Shared bills and payments will appear here.</span></div></td></tr>`}</tbody></table></div>
    </section>`;
}

function renderBudgets() {
  const month = today.slice(0, 7);
  const calculate = pyodide.globals.get("budgets_json");
  let budgets;
  try {
    budgets = JSON.parse(calculate(JSON.stringify(state), month));
  } finally {
    calculate.destroy();
  }
  const rows = budgets.map((item) => {
    const percent = item.allocated_paise ? Math.min(item.spent_paise / item.allocated_paise * 100, 100) : 0;
    return `<article class="budget-row"><div class="budget-head"><strong>${escapeHtml(item.category)}</strong><span>${formatMoney(item.spent_paise)} / ${formatMoney(item.allocated_paise)}</span></div>
      <div class="progress-track"><span style="width:${percent}%" class="${percent >= 90 ? "critical" : ""}"></span></div>
      <small>${percent.toFixed(0)}% used · ${formatMoney(item.allocated_paise - item.spent_paise)} remaining</small></article>`;
  }).join("");
  return `${pageHeader("Budgets", "Set monthly limits and watch actual recorded spending.")}
    <section class="panel"><h2>Set a monthly budget</h2><form id="budget-form" class="form-card"><div class="form-grid">
      <label>Category<select name="category">${categoryOptions(["Total", ...expenseCategories])}</select></label>
      <label>Amount (₹)<input name="amount" type="number" inputmode="decimal" min="0.01" step="0.01" placeholder="0.00" required></label>
    </div><button class="primary-button" type="submit">Save this month’s budget</button></form></section>
    <section class="panel"><div class="panel-heading"><div><h2>${escapeHtml(month)} budget status</h2><p>Expenses count when recorded as paid.</p></div></div>
      ${rows || `<div class="empty-state"><strong>No budgets set</strong><span>Add a category or total budget above.</span></div>`}</section>`;
}

function renderAnalytics(dashboard) {
  const categoryRows = dashboard.category_totals.map((item) => {
    const max = dashboard.category_totals[0]?.amount_paise || 1;
    const percent = item.amount_paise / max * 100;
    return `<div class="chart-row"><div><span>${escapeHtml(item.category)}</span><strong>${formatMoney(item.amount_paise)}</strong></div>
      <div class="progress-track"><span style="width:${percent}%"></span></div></div>`;
  }).join("");
  const monthlyRows = dashboard.month_totals.map((item) => {
    const total = Math.max(item.income_paise, item.expense_paise, 1);
    return `<div class="month-chart"><strong>${escapeHtml(item.month)}</strong>
      <span class="bar income-bar" style="width:${item.income_paise / total * 100}%"></span>
      <span class="bar expense-bar" style="width:${item.expense_paise / total * 100}%"></span>
      <small>Received ${formatMoney(item.income_paise)} · Spent ${formatMoney(item.expense_paise)}</small></div>`;
  }).join("");
  return `${pageHeader("Analytics", "Simple charts based only on your browser’s saved entries.")}
    <div class="content-grid"><section class="panel"><h2>Spending by category</h2>
      ${categoryRows || `<div class="empty-state"><strong>No expenses to chart</strong><span>Add an expense to see category totals.</span></div>`}</section>
      <section class="panel"><h2>Monthly money in and out</h2><div class="chart-legend"><span><i class="legend-income"></i>Received</span><span><i class="legend-expense"></i>Spent</span></div>
      ${monthlyRows || `<div class="empty-state"><strong>No monthly activity yet</strong><span>Transactions will appear here.</span></div>`}</section></div>`;
}

function renderInternship() {
  const calculate = pyodide.globals.get("internship_json");
  let metrics;
  try {
    metrics = JSON.parse(calculate(JSON.stringify(state), today));
  } finally {
    calculate.destroy();
  }
  const internship = state.internship;
  return `${pageHeader("Internship tracker", "Keep actual records separate from expected future money.")}
    <section class="metric-grid three">
      ${moneyCard("Days remaining", metrics.remaining_days, `${metrics.completed_days} completed of ${metrics.duration_days}`)}
      ${moneyCard("Expected future income", metrics.expected_income_paise, "Not added to account balance", "positive")}
      ${moneyCard("Projected balance", metrics.projected_balance_paise, "Estimate only")}</section>
    <section class="panel"><h2>Internship assumptions</h2><form id="internship-form" class="form-card">
      <div class="form-grid">
        <label>Company<input name="company" value="${escapeHtml(internship.company)}" maxlength="80"></label>
        <label>Start date<input name="startDate" type="date" value="${escapeHtml(internship.start_date)}" required></label>
        <label>End date<input name="endDate" type="date" value="${escapeHtml(internship.end_date)}" required></label>
        <label>Monthly stipend (₹)<input name="stipend" type="number" min="0" step="0.01" value="${internship.monthly_stipend_paise / 100}"></label>
        <label>Expected from home, monthly (₹)<input name="home" type="number" min="0" step="0.01" value="${internship.expected_home_paise / 100}"></label>
        <label>Rent, monthly (₹)<input name="rent" type="number" min="0" step="0.01" value="${internship.rent_paise / 100}"></label>
        <label>Electricity, monthly (₹)<input name="electricity" type="number" min="0" step="0.01" value="${internship.electricity_paise / 100}"></label>
        <label>Other recurring, monthly (₹)<input name="other" type="number" min="0" step="0.01" value="${internship.other_recurring_paise / 100}"></label>
      </div><button class="primary-button" type="submit">Save assumptions</button></form></section>`;
}

function renderRecurring() {
  const entries = state.recurring.map((item) => `<div class="recurring-row">
    <div><strong>${escapeHtml(item.title)}</strong><small>${escapeHtml(item.frequency)} · Due ${escapeHtml(item.next_due_date)} · ${escapeHtml(item.category)}</small></div>
    <strong>${formatMoney(item.amount_paise)}</strong>
    <button class="secondary-button" data-pay-recurring="${escapeHtml(item.id)}">Mark paid</button>
    <button class="icon-button row-delete" data-delete-recurring="${escapeHtml(item.id)}" aria-label="Delete recurring item">×</button>
  </div>`).join("");
  return `${pageHeader("Recurring expenses", "Scheduled items do not affect your balance until you mark them paid.")}
    <section class="panel"><h2>Schedule an expense</h2><form id="recurring-form" class="form-card">
      <div class="form-grid"><label>Title<input name="title" required maxlength="80" placeholder="e.g. Rent"></label>
        <label>Amount (₹)<input name="amount" type="number" inputmode="decimal" min="0.01" step="0.01" placeholder="0.00" required></label>
        <label>Category<input name="category" value="Accommodation" required maxlength="50"></label>
        <label>Frequency<select name="frequency"><option>Monthly</option><option>Weekly</option><option>Daily</option></select></label>
        <label>Next due<input name="due" type="date" value="${today}" required></label>
        <label>Account<select name="accountId">${accountOptions()}</select></label></div>
      <button class="primary-button" type="submit">Add recurring expense</button></form></section>
    <section class="panel"><h2>Upcoming</h2>${entries || `<div class="empty-state"><strong>No upcoming expenses</strong><span>Recurring payments you add will appear here.</span></div>`}</section>`;
}

function renderSettings() {
  return `${pageHeader("Settings", "Names and application data are saved locally in this browser.")}
    <section class="panel"><h2>People</h2><form id="settings-form" class="form-card"><div class="form-grid">
      <label>Your name<input name="userName" value="${escapeHtml(state.settings.user_name)}" maxlength="50" required></label>
      <label>Friend’s name<input name="friendName" value="${escapeHtml(state.settings.friend_name)}" maxlength="50" required></label>
      <label>Currency<select name="currency"><option value="INR" ${state.settings.currency === "INR" ? "selected" : ""}>INR — Indian Rupee</option><option value="USD" ${state.settings.currency === "USD" ? "selected" : ""}>USD — US Dollar</option></select></label>
    </div><button class="primary-button" type="submit">Save settings</button></form></section>
    <section class="panel"><h2>App icon picture</h2><div class="icon-editor">
      <div class="icon-preview" id="icon-preview">${state.settings.app_icon_url ? `<img src="${escapeHtml(state.settings.app_icon_url)}" alt="Current app icon">` : "P"}</div>
      <div class="icon-controls"><label>Choose an image<input id="app-icon-upload" name="appIcon" type="file" accept="image/png,image/jpeg,image/webp"></label>
        <p>PNG, JPEG, or WebP up to 5 MB. It will be resized for the app logo and browser tab icon, and stored only in this browser.</p>
        <button class="secondary-button" id="remove-app-icon" type="button" ${state.settings.app_icon_url ? "" : "hidden"}>Use default icon</button></div>
    </div></section>
    <section class="panel warning-panel"><h2>Clear browser data</h2><p>This permanently removes PocketLedger records from this browser. There is no cloud copy or restore file.</p>
      <button class="danger-button" id="clear-data" type="button">Clear all local data</button></section>
    <p class="privacy-note"><strong>Local-only storage:</strong> PocketLedger writes to this browser’s local storage. Data is not synchronized to other devices, and clearing browser site data will remove it.</p>`;
}

function render() {
  const dashboard = getDashboard();
  navigation.innerHTML = navItems.map(([label, icon]) =>
    `<button class="nav-link ${currentPage === label ? "active" : ""}" type="button" data-navigate="${escapeHtml(label)}" aria-current="${currentPage === label ? "page" : "false"}">
      <span class="nav-icon" aria-hidden="true">${icon}</span><span>${escapeHtml(label)}</span></button>`
  ).join("");
  const pages = {
    "Overview": () => renderOverview(dashboard),
    "Transactions": renderTransactions,
    "Add Expense": () => renderEntryPage(false),
    "Add Money": () => renderEntryPage(true),
    "Accounts & Wallets": () => renderAccounts(dashboard),
    "Shared & Settlements": () => renderShared(dashboard),
    "Budgets": renderBudgets,
    "Internship Tracker": renderInternship,
    "Recurring Expenses": renderRecurring,
    "Analytics": () => renderAnalytics(dashboard),
    "Settings": renderSettings,
  };
  main.innerHTML = pages[currentPage]();
  applyAppIcon();
  closeMenu();
}

function applyAppIcon() {
  const iconUrl = state.settings.app_icon_url || "./assets/pocketledger-icon.svg";
  document.querySelector("#app-favicon").href = iconUrl;
  document.querySelector("#app-touch-icon").href = iconUrl;
  const brandMark = document.querySelector("#brand-mark");
  brandMark.innerHTML = state.settings.app_icon_url
    ? `<img src="${escapeHtml(state.settings.app_icon_url)}" alt="">`
    : "P";
}

async function imageAsAppIcon(file) {
  const allowedTypes = ["image/png", "image/jpeg", "image/webp"];
  if (!allowedTypes.includes(file.type)) throw new Error("Choose a PNG, JPEG, or WebP image.");
  if (file.size > 5 * 1024 * 1024) throw new Error("The image must be 5 MB or smaller.");

  const image = await createImageBitmap(file);
  const size = 128;
  const scale = Math.max(size / image.width, size / image.height);
  const width = image.width * scale;
  const height = image.height * scale;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const context = canvas.getContext("2d");
  if (!context) throw new Error("This browser cannot process the selected image.");
  context.drawImage(image, (size - width) / 2, (size - height) / 2, width, height);
  image.close();
  return canvas.toDataURL("image/png");
}

function showToast(message, type = "success") {
  toastRegion.innerHTML = `<div class="toast ${type}">${escapeHtml(message)}</div>`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toastRegion.innerHTML = ""; }, 4000);
}

function saveAndRender(message) {
  persist();
  render();
  if (message) showToast(message);
}

function formValues(form) {
  return Object.fromEntries(new FormData(form).entries());
}

function addIncomeExpense(values, type) {
  const amount = parsePaise(values.amount);
  state.transactions.push({
    id: crypto.randomUUID(),
    type,
    amount_paise: amount,
    account_id: values.accountId,
    title: values.title.trim(),
    category: values.category,
    date: values.date,
    payment_method: values.paymentMethod,
    expense_type: values.expenseType || "personal",
    paid_by: "me",
  });
}

function nextDueDate(value, frequency) {
  const due = new Date(`${value}T12:00:00`);
  if (frequency === "Daily") due.setDate(due.getDate() + 1);
  else if (frequency === "Weekly") due.setDate(due.getDate() + 7);
  else due.setMonth(due.getMonth() + 1);
  return due.toISOString().slice(0, 10);
}

main.addEventListener("change", (event) => {
  if (event.target.matches("#app-icon-upload")) {
    const file = event.target.files?.[0];
    if (!file) return;
    imageAsAppIcon(file).then((iconUrl) => {
      state.settings.app_icon_url = iconUrl;
      persist();
      render();
      showToast("App icon updated on this device.");
    }).catch((error) => {
      event.target.value = "";
      showToast(error.message || "Could not use that image.", "error");
    });
    return;
  }
  if (event.target.matches("[data-record-type]")) {
    const form = event.target.closest("form");
    const category = form.querySelector('[name="category"]');
    const choices = event.target.value === "income" ? incomeCategories : expenseCategories;
    category.innerHTML = categoryOptions(choices);
  }
});

main.addEventListener("submit", (event) => {
  const form = event.target;
  if (!(form instanceof HTMLFormElement)) return;
  event.preventDefault();
  try {
    const values = formValues(form);
    if (form.id === "quick-form" || form.id === "entry-form") {
      const kind = form.id === "quick-form" ? values.recordType : form.dataset.formKind;
      addIncomeExpense(values, kind === "income" ? "income" : "expense");
      saveAndRender(kind === "income" ? "Income saved on this device." : "Expense saved on this device.");
    } else if (form.id === "account-form") {
      const name = values.name.trim();
      if (state.accounts.some((account) => account.name.toLowerCase() === name.toLowerCase())) {
        throw new Error("An account with that name already exists.");
      }
      const opening = values.opening === "" ? 0 : parsePaiseAllowZero(values.opening);
      state.accounts.push({
        id: crypto.randomUUID(), name, type: values.type, opening_balance_paise: opening,
      });
      saveAndRender("Account created.");
    } else if (form.id === "transfer-form") {
      if (values.from === values.to) throw new Error("Choose two different accounts.");
      state.transactions.push({
        id: crypto.randomUUID(), type: "transfer", amount_paise: parsePaise(values.amount),
        account_id: values.from, target_account_id: values.to, date: values.date, title: "Account transfer",
      });
      saveAndRender("Transfer saved. Total balance is unchanged.");
    } else if (form.id === "shared-form") {
      const amount = parsePaise(values.amount);
      let myShare;
      if (values.split === "equal") myShare = Math.floor(amount / 2);
      else if (values.split === "individual") myShare = amount;
      else if (values.split === "individual_friend") myShare = 0;
      else myShare = parsePaiseAllowZero(values.myShare);
      const friendShare = amount - myShare;
      if (myShare > amount) throw new Error("Your share cannot exceed the total amount.");
      state.transactions.push({
        id: crypto.randomUUID(), type: "shared", amount_paise: amount,
        account_id: values.accountId, title: values.title.trim(), category: values.category.trim(),
        date: values.date, paid_by: values.paidBy, split: values.split,
        my_share_paise: myShare, friend_share_paise: friendShare,
      });
      saveAndRender("Shared expense saved.");
    } else if (form.id === "settlement-form") {
      state.transactions.push({
        id: crypto.randomUUID(), type: values.direction === "in" ? "settlement_in" : "settlement_out",
        amount_paise: parsePaise(values.amount), account_id: values.accountId,
        date: values.date, payment_method: values.paymentMethod,
        title: values.direction === "in" ? "Settlement received" : "Settlement paid",
      });
      saveAndRender("Settlement saved. It is not counted as income or expense.");
    } else if (form.id === "budget-form") {
      const amount = parsePaise(values.amount);
      const month = today.slice(0, 7);
      state.budgets[month] = { ...(state.budgets[month] || {}), [values.category]: amount };
      saveAndRender("Budget saved.");
    } else if (form.id === "internship-form") {
      if (values.endDate < values.startDate) throw new Error("End date must be on or after the start date.");
      state.internship = {
        ...state.internship, company: values.company.trim(), start_date: values.startDate,
        end_date: values.endDate,
        monthly_stipend_paise: parsePaiseAllowZero(values.stipend),
        expected_home_paise: parsePaiseAllowZero(values.home),
        rent_paise: parsePaiseAllowZero(values.rent),
        electricity_paise: parsePaiseAllowZero(values.electricity),
        other_recurring_paise: parsePaiseAllowZero(values.other),
      };
      saveAndRender("Internship assumptions saved.");
    } else if (form.id === "recurring-form") {
      state.recurring.push({
        id: crypto.randomUUID(), title: values.title.trim(), amount_paise: parsePaise(values.amount),
        category: values.category.trim(), frequency: values.frequency, next_due_date: values.due,
        account_id: values.accountId,
      });
      saveAndRender("Recurring item scheduled. No balance was changed.");
    } else if (form.id === "settings-form") {
      state.settings.user_name = values.userName.trim();
      state.settings.friend_name = values.friendName.trim();
      state.settings.currency = values.currency;
      saveAndRender("Settings saved.");
    }
  } catch (error) {
    showToast(error.message || "Could not save this entry.", "error");
  }
});

function parsePaiseAllowZero(value) {
  const text = String(value ?? "").trim();
  if (!/^\d+(?:\.\d{1,2})?$/.test(text)) throw new Error("Enter a valid non-negative amount.");
  const [whole, fraction = ""] = text.split(".");
  const amount = Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
  if (!Number.isSafeInteger(amount)) throw new Error("Amount is too large.");
  return amount;
}

main.addEventListener("click", (event) => {
  const navigate = event.target.closest("[data-navigate]");
  if (navigate) {
    currentPage = navigate.dataset.navigate;
    render();
    main.focus();
    return;
  }
  const removeTransaction = event.target.closest("[data-delete]");
  if (removeTransaction) {
    const transaction = state.transactions.find((item) => item.id === removeTransaction.dataset.delete);
    if (transaction && confirm(`Delete “${transaction.title}”? This cannot be undone.`)) {
      state.transactions = state.transactions.filter((item) => item.id !== transaction.id);
      saveAndRender("Transaction deleted.");
    }
    return;
  }
  const payRecurring = event.target.closest("[data-pay-recurring]");
  if (payRecurring) {
    const item = state.recurring.find((row) => row.id === payRecurring.dataset.payRecurring);
    if (!item) return;
    state.transactions.push({
      id: crypto.randomUUID(), type: "expense", amount_paise: item.amount_paise,
      account_id: item.account_id, title: item.title, category: item.category,
      date: item.next_due_date, payment_method: "UPI", expense_type: "personal", paid_by: "me",
    });
    item.next_due_date = nextDueDate(item.next_due_date, item.frequency);
    saveAndRender("Recurring expense marked paid.");
    return;
  }
  const removeRecurring = event.target.closest("[data-delete-recurring]");
  if (removeRecurring) {
    if (confirm("Remove this recurring schedule? Recorded transactions will remain.")) {
      state.recurring = state.recurring.filter((row) => row.id !== removeRecurring.dataset.deleteRecurring);
      saveAndRender("Recurring schedule removed.");
    }
    return;
  }
  if (event.target.closest("#clear-data")) {
    if (confirm("Permanently clear all PocketLedger data stored in this browser?")) {
      localStorage.removeItem(STORAGE_KEY);
      state = initialState();
      saveAndRender("Local data cleared.");
    }
    return;
  }
  if (event.target.closest("#remove-app-icon")) {
    state.settings.app_icon_url = "";
    saveAndRender("Default app icon restored.");
  }
});

function openMenu() {
  sidebar.classList.add("open");
  backdrop.hidden = false;
  menuToggle.setAttribute("aria-expanded", "true");
}

function closeMenu() {
  sidebar.classList.remove("open");
  backdrop.hidden = true;
  menuToggle.setAttribute("aria-expanded", "false");
}

menuToggle.addEventListener("click", () => {
  sidebar.classList.contains("open") ? closeMenu() : openMenu();
});
backdrop.addEventListener("click", closeMenu);
navigation.addEventListener("click", (event) => {
  const button = event.target.closest("[data-navigate]");
  if (!button) return;
  currentPage = button.dataset.navigate;
  render();
  main.focus();
});
document.querySelector(".brand").addEventListener("click", (event) => {
  event.preventDefault();
  currentPage = "Overview";
  render();
  main.focus();
});

async function start() {
  const message = document.querySelector("#loading-message");
  try {
    state = loadState();
    pyodide = await loadPyodide();
    const sourceUrl = new URL("./finance.py", import.meta.url);
    const response = await fetch(sourceUrl);
    if (!response.ok) throw new Error(`Could not load Python finance logic (${response.status}).`);
    await pyodide.runPythonAsync(await response.text());
    render();
  } catch (error) {
    console.error(error);
    main.innerHTML = `<div class="error-state"><h1>PocketLedger could not start</h1>
      <p>${escapeHtml(error.message || "An unexpected startup error occurred.")}</p>
      <p>Open this app through a web server or static host (not as a file:// URL), and ensure the Pyodide runtime can load.</p>
      <button class="secondary-button" onclick="location.reload()">Try again</button></div>`;
    message.textContent = "Startup failed.";
  }
}

start();
