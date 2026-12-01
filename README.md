# PocketLedger

PocketLedger is a local-first personal finance and shared-expense application built with Python and Streamlit. Financial records are stored permanently in `data/pocketledger.db`.

## Install

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Run

```powershell
py -m streamlit run app.py
```

Open the local URL printed by Streamlit.

On this Windows setup, the active-control policy blocks pandas' native extension
when it is imported from the project `.venv`. Use the global Python launcher
command above instead of activating that virtual environment.

## Accounting model

- Monetary values are stored as integer paise.
- Account balances derive from the opening balance plus ledger credits and debits.
- Shared-expense payer wallets decrease by the full paid amount.
- Individual beneficiary shares derive receivables and payables.
- Settlements move account balances without creating income or expense entries.
- Internal transfers produce paired ledger entries and do not change total available funds.
- Recurring expenses are not posted until the user confirms payment.

## Backups

Automatic startup backup support is implemented through `services/backup_service.py`. Manual and restore operations are available in Settings. Backups use SQLite's backup API and are stored in `backups/`.

Generated PDF and Excel files are stored in `reports/`.
