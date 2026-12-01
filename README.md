# PocketLedger

PocketLedger is a static, browser-based personal finance app. The interface is HTML/CSS/JavaScript, and financial calculations run in Python through Pyodide (WebAssembly) inside the visitor's browser.

## Data and privacy

- There is no application server and no database.
- Transactions and settings are stored in that browser's `localStorage`; they are not sent to PocketLedger hosting.
- Data is specific to the browser and site origin. It does not sync to another device or another domain.
- Clearing site data or using private browsing can remove the records. This version has no export, import, or restore feature.
- The app downloads the Pyodide runtime from jsDelivr to execute its Python calculations. The runtime is code only; PocketLedger does not send transaction data to that CDN.
- In Settings, choose a PNG, JPEG, or WebP image up to 5 MB to use as the app logo and browser tab icon. The image is resized and stored in the same browser-local settings.
- Do not use shared devices or treat browser storage as encrypted financial storage.
- PDF/report generation has been removed.

## Run locally

Serve this folder over HTTP; opening `index.html` directly as a `file://` URL is not supported because the browser must load the Python module and Pyodide runtime.

```powershell
py -m http.server 8000
```

Then open `http://localhost:8000`.

No Python packages or build step are needed. Internet access is needed for the initial Pyodide runtime download.

## Static hosting

The repository root contains `index.html`, so it can be deployed as a static site:

- **GitHub Pages:** enable Pages for the repository and publish from the root (or the chosen branch's root).
- **Vercel:** import the repository as a static site; no framework preset, build command, or output directory is required.

The app's records stay in each visitor's browser. A hosted static site distributes the app files, not a shared account or database.

## Financial model

Amounts are stored as integer paise. Python logic in `assets/finance.py` calculates balances from opening balances and browser-stored ledger entries. Transfers preserve total account balance; settlements change balances and outstanding shared dues without being treated as income or spending. Shared bills deduct the full amount from the payer when the payer is the user, while personal spending and the other participant's share are accounted for separately.

## Tests

The calculation tests use only the Python standard library:

```powershell
py -m unittest discover -s tests -v
```

## Previous local data

The earlier Streamlit version used `data/pocketledger.db`. This static version does not read or modify that database, and it does not automatically migrate its contents. The existing database and backup files are left untouched on the development machine and ignored by Git.
