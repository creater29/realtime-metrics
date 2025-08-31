import os
from datetime import datetime, timedelta

import pandas as pd
import requests
import streamlit as st

# Optional auto-refresh: use streamlit-extras if available, otherwise fallback
try:
    from streamlit_extras.app_refresh import st_autorefresh as _st_autorefresh
except Exception:
    def _st_autorefresh(interval: int, key: str):
        # Fallback: trigger rerun approximately every `interval` ms using session_state
        import time
        k = f"_auto_refresh_{key}"
        now = time.time()
        last = st.session_state.get(k, 0.0)
        if now - last >= (interval / 1000.0):
            st.session_state[k] = now
            st.experimental_rerun()

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Realtime Metrics Dashboard", layout="wide")

if "jwt" not in st.session_state:
    st.session_state.jwt = None
if "email" not in st.session_state:
    st.session_state.email = None


def api_headers():
    headers = {"Content-Type": "application/json"}
    if st.session_state.jwt:
        headers["Authorization"] = f"Bearer {st.session_state.jwt}"
    return headers


def login_form():
    with st.form("login"):
        st.write("Sign in")
        email = st.text_input("Email", value=st.session_state.email or "user@example.com")
        password = st.text_input("Password", type="password", value="password")
        submitted = st.form_submit_button("Login")
        if submitted:
            try:
                r = requests.post(f"{BACKEND_URL}/auth/login", json={"email": email, "password": password}, timeout=10)
                r.raise_for_status()
                data = r.json()
                st.session_state.jwt = data["access_token"]
                st.session_state.email = email
                st.success("Logged in")
                st.experimental_rerun()
            except requests.RequestException as e:
                st.error(f"Login failed: {e}")


def guard():
    if not st.session_state.jwt:
        st.warning("Please log in to view the dashboard.")
        login_form()
        st.stop()


with st.sidebar:
    st.title("Controls")

    page = st.selectbox("Page", ["Dashboard", "Live"])

    # Date range controls
    now = datetime.utcnow()
    default_start = now - timedelta(hours=1)

    start_dt = st.date_input("Start date", value=default_start.date())
    start_time = st.time_input("Start time", value=default_start.time().replace(microsecond=0))
    end_dt = st.date_input("End date", value=now.date(), key="end_date")
    end_time = st.time_input("End time", value=now.time().replace(microsecond=0), key="end_time")

    metric = st.selectbox("Metric", ["page_view", "signup", "purchase"], index=0)

    refresh_seconds = st.slider("Refresh (seconds)", 5, 60, 10)


if page == "Dashboard":
    guard()
    # Auto-refresh via streamlit-extras based on sidebar slider
    _st_autorefresh(interval=int(refresh_seconds) * 1000, key="dashboard_autorefresh")

    start_iso = datetime.combine(start_dt, start_time).isoformat() + "Z"
    end_iso = datetime.combine(end_dt, end_time).isoformat() + "Z"

    params = {"start": start_iso, "end": end_iso, "metric_name": metric}
    try:
        r = requests.get(f"{BACKEND_URL}/metrics/historical", params=params, headers=api_headers(), timeout=15)
        r.raise_for_status()
        data = r.json()
    except requests.RequestException as e:
        st.error(f"Failed to load metrics: {e}")
        data = []

    if data:
        df = pd.DataFrame(data)
        df["window_start"] = pd.to_datetime(df["window_start"])  # ensure datetime
        df.set_index("window_start", inplace=True)
        st.subheader(f"Historical: {metric}")
        st.line_chart(df["value"])
        st.dataframe(df)
    else:
        st.info("No data for selection yet.")

elif page == "Live":
    guard()

    st.info("Live view refreshes automatically.")

    # Auto-refresh via streamlit-extras based on sidebar slider
    _st_autorefresh(interval=int(refresh_seconds) * 1000, key="live_autorefresh")

    try:
        r = requests.get(f"{BACKEND_URL}/metrics/live", headers=api_headers(), timeout=10)
        r.raise_for_status()
        live = r.json()
        counts = live.get("counts", {})
        df = pd.DataFrame(list(counts.items()), columns=["metric", "count"]).set_index("metric")
        st.bar_chart(df)
    except requests.RequestException as e:
        st.error(f"Failed to load live metrics: {e}")

    st.caption("This page can be refreshed periodically by enabling auto-refresh in Streamlit reruns.")

