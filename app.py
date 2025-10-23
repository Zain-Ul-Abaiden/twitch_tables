"""
Streamlit app to browse twitch_streamers table with pagination.

Usage:
  - Set the DATABASE_URL environment variable to your PostgreSQL connection string, or edit the default below.
  - Install requirements from requirements.txt.
  - Run: streamlit run app.py

Features:
  - Secure DB connection using SQLAlchemy (psycopg2 driver).
  - Pagination with LIMIT/OFFSET (50 records per page).
  - Next/Previous page controls.
  - Error handling for DB connectivity and queries.
"""

import os
import math
import logging

# Reduce Streamlit/info logs before importing Streamlit. This lowers the logger
# level for Streamlit internals so deprecation/info lines (like the
# `use_container_width` notice) are not printed to the console during startup.
logging.basicConfig(level=logging.ERROR)
# Also set an env var that Streamlit may read and explicitly silence the
# Streamlit logger namespace. Doing this before importing `streamlit` helps
# prevent noisy startup messages.
os.environ.setdefault("STREAMLIT_LOG_LEVEL", "error")
logging.getLogger("streamlit").setLevel(logging.ERROR)
logging.getLogger("streamlit.runtime").setLevel(logging.ERROR)

import streamlit as st
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# Configuration
DEFAULT_DATABASE_URL = (
    "postgresql://neondb_owner:npg_tHIbaML3BF9P@ep-dry-lake-ahla5yt9-pooler.c-3.us-east-1.aws.neon.tech/"
    "neondb?sslmode=require&channel_binding=require"
)
PAGE_SIZE = 50
TABLE_NAME = "twitch_streamers"

# Helper: get DB URL from env or fallback
def get_database_url():
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)

# Helper: create SQLAlchemy engine
@st.cache_resource
def get_engine(db_url: str):
    # echo=False for production; set True for debugging
    return create_engine(db_url, pool_pre_ping=True)

# Query a single page of data
def fetch_page(engine, page: int, page_size: int = PAGE_SIZE):
    offset = page * page_size
    query = text(f"SELECT image_url, rank, streamer_name, avg_viewers, time_streamed, peak_viewers, "
                 f"hours_watched, followers_gained, total_followers, total_views "
                 f"FROM {TABLE_NAME} "
                 f"ORDER BY rank ASC "
                 f"LIMIT :limit OFFSET :offset")
    params = {"limit": page_size, "offset": offset}
    with engine.connect() as conn:
        result = conn.execute(query, params)
        df = pd.DataFrame(result.fetchall(), columns=result.keys())
    return df

# Get total row count for pagination
def fetch_total_count(engine):
    query = text(f"SELECT COUNT(*) FROM {TABLE_NAME}")
    with engine.connect() as conn:
        result = conn.execute(query)
        total = result.scalar()
    return int(total)


# Streamlit UI
def main():
    st.set_page_config(page_title="Twitch Streamers Stats", layout="wide")
    st.title("Twitch Streamers Stats")

    db_url = get_database_url()

    # Connect and handle errors
    try:
        engine = get_engine(db_url)
    except SQLAlchemyError as e:
        st.error(f"Error creating database engine: {e}")
        st.stop()
    except Exception as e:
        st.error(f"Unexpected error setting up DB engine: {e}")
        st.stop()

    # Fetch total count safely
    try:
        total_rows = fetch_total_count(engine)
    except SQLAlchemyError as e:
        st.error(f"Database query error when counting rows: {e}")
        st.stop()
    except Exception as e:
        st.error(f"Unexpected error when counting rows: {e}")
        st.stop()

    total_pages = max(1, math.ceil(total_rows / PAGE_SIZE))

    # Session state for current page
    if "page" not in st.session_state:
        st.session_state.page = 0
    # Pagination controls
    def prev_page_callback():
        if st.session_state.page > 0:
            st.session_state.page -= 1

    def next_page_callback():
        if st.session_state.page < total_pages - 1:
            st.session_state.page += 1

    def goto_page_callback(page_index: int):
        # ensure bounds
        page_index = max(0, min(page_index, total_pages - 1))
        st.session_state.page = int(page_index)

    # Auto-refresh controls
    auto_refresh = st.checkbox("Auto-refresh (poll DB)", value=False)
    refresh_interval = st.number_input("Refresh every (seconds)", min_value=5, max_value=3600, value=30, step=5) if auto_refresh else None

    # Layout: Prev | Page info | Next
    col1, col2, col3 = st.columns([1, 2, 1])
    with col1:
        st.button("Previous", on_click=prev_page_callback)

    with col2:
        st.write(f"Page {st.session_state.page + 1} of {total_pages} — {total_rows} total streamers")

    with col3:
        st.button("Next", on_click=next_page_callback)

    # Allow jump to page with a reliable callback
    goto = st.number_input("Go to page", min_value=1, max_value=total_pages, value=st.session_state.page + 1, step=1)
    st.button("Go", on_click=goto_page_callback, args=(goto - 1,))

    # If auto-refresh enabled, inject a small JS interval to reload the page periodically.
    # This forces the app to re-run and read fresh rows from the DB.
    if auto_refresh and refresh_interval:
        # Multiply by 1000 for milliseconds
        ms = int(refresh_interval) * 1000
        refresh_script = f"<script>setInterval(()=>location.reload(), {ms});</script>"
        st.markdown(refresh_script, unsafe_allow_html=True)

    # Fetch current page
    try:
        df = fetch_page(engine, st.session_state.page, PAGE_SIZE)
    except SQLAlchemyError as e:
        st.error(f"Database query error when fetching page: {e}")
        st.stop()
    except Exception as e:
        st.error(f"Unexpected error when fetching page: {e}")
        st.stop()

    # Display data
    if df.empty:
        st.info("No rows found for this page.")
    else:
        # Render images as circular avatars before the rank using an HTML table.
        # This avoids downloading images server-side; the browser will fetch them.
        import html as _html

        # Define table styles. Keep styles scoped inline so Streamlit renders them.
        table_style = (
            "<style>"
            "table.streamlit-table{width:100%;border-collapse:collapse;font-family:inherit;}"
            "table.streamlit-table th, table.streamlit-table td{padding:8px;text-align:left;border-bottom:1px solid #eee;}"
            "table.streamlit-table img.avatar{width:48px;height:48px;object-fit:cover;border-radius:50%;display:block;}"
            "table.streamlit-table th{background:#f6f6f6;font-weight:600;}"
            "</style>"
        )

        # Columns to display (image will be rendered separately)
        display_cols = [c for c in df.columns if c != "image_url"]

        # Build HTML table
        header_cells = "".join(f"<th>{_html.escape(col)}</th>" for col in [""] + display_cols)
        rows_html = []
        for _, row in df.iterrows():
            img_url = row.get("image_url") or ""
            # Use a small placeholder if no image URL
            if not img_url:
                img_url = "https://via.placeholder.com/48?text=%20"

            # Start row with avatar cell
            avatar_td = f"<td><img class=\"avatar\" src=\"{_html.escape(str(img_url))}\" alt=\"avatar\"/></td>"

            # Other cells
            other_tds = "".join(f"<td>{_html.escape(str(row[col]))}</td>" for col in display_cols)
            rows_html.append(f"<tr>{avatar_td}{other_tds}</tr>")

        table_html = (
            table_style
            + "<table class=\"streamlit-table\">"
            + f"<thead><tr>{header_cells}</tr></thead>"
            + "<tbody>"
            + "".join(rows_html)
            + "</tbody></table>"
        )

        st.markdown(table_html, unsafe_allow_html=True)


if __name__ == "__main__":
    main()
