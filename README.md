# CostRequest Legal (sample)

Matter expense and fee tracking for a law firm: expenses and time per matter,
cost analysis per client and for all clients, saved matters, and printable fee notes.

## Files
- `app.py` the Streamlit app
- `db.py` the database layer (SQLAlchemy: Postgres in production, SQLite for testing)
- `requirements.txt` Python packages
- `logo.png` firm logo
- `.streamlit/config.toml` theme
- `.streamlit/secrets.toml.example` shows the secrets the app reads

## Keep client data out of Git
Git holds the code only. Client names, amounts and invoices live in the database.
`.gitignore` already blocks `secrets.toml` and `*.db` files. Do not remove those lines.

## Set up a permanent private database
1. Create a Postgres database (for example a free Supabase project).
2. Copy its connection string. On Streamlit Cloud use the pooler (IPv4) connection string
   if the direct one does not connect.
3. In Streamlit Cloud open the app, App settings, Secrets, and paste:

```
[database]
url = "postgresql://USER:PASSWORD@HOST:5432/postgres"

[app]
password = "choose-a-long-passcode"
```
4. Save. The app creates its tables the first time it connects.

Without a database URL the app uses a local SQLite file. On Streamlit Cloud that file
is erased when the app restarts, so it is for testing only.

## Access
The `[app] password` secret adds a passcode screen. For stronger protection, also make
the app private in Streamlit Cloud (Share settings) and invite viewers by email.

## Tables
`matters`, `expense_lines`, `time_lines`, `invoices` (frozen HTML copy of each issued fee note),
`settings` (firm and invoice details).

## Run locally
```
pip install -r requirements.txt
streamlit run app.py
```
