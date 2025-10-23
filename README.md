# Twitch Streamers — Paginated Streamlit Viewer

This small Streamlit app connects to a PostgreSQL database and lets you browse the `twitch_streamers` table in pages of 50 rows.

Files

- `app.py` — The Streamlit application.
- `requirements.txt` — Python dependencies.

Setup

1. Create a Python virtual environment (recommended).

   powershell:

   ```powershell
   python -m venv .venv; .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

2. Set the `DATABASE_URL` environment variable if you prefer not to use the embedded default connection string. Example (PowerShell):

   ```powershell
   $env:DATABASE_URL = 'postgresql://user:pass@host/dbname?sslmode=require&channel_binding=require'
   ```

Running

```powershell
streamlit run app.py
```

The app will open in your browser. Use the Next/Previous buttons or enter a page number to navigate.

Notes

- The default DB connection in `app.py` uses the connection string you provided. For security, prefer setting `DATABASE_URL` instead of editing the file.
- The app fetches only the current page using SQL LIMIT/OFFSET to minimize memory and bandwidth when browsing large tables.
- If you get connection issues, ensure your network and the Neon DB allow connections from your IP and that any required SSL parameters are present.

License: MIT
