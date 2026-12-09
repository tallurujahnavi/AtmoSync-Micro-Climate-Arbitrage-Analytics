"""
AtmoSync: Micro-Climate Arbitrage Analytics
Main Application Entrypoint with Role-Based Access Control (RBAC)
"""

import sys
from pathlib import Path
import streamlit as st

src_dir = Path(__file__).resolve().parent / "src"
sys.path.insert(0, str(src_dir))
sys.path.insert(0, str(src_dir / "views"))

from views.auth_view import render_auth_page
from views.cold_chain_view import render_cold_chain_view
from views.agro_view import render_agro_suitability_view
from views.supply_chain_view import render_supply_chain_view
from alerts import get_alert_history
from arbitrage import CROPS
from audit_logger import GLOBAL_AUDIT_LEDGER

st.set_page_config(page_title="AtmoSync: Micro--Climate Arbitrage", page_icon="🌾", layout="wide")

ROLE_WORKSPACE_MAP = {
    "Commodities Trader": ("💼 Trader Arbitrage Dashboard", render_cold_chain_view),
    "Agronomist": ("🌾 Crop & Climate Lab", render_agro_suitability_view),
    "Farm Manager": ("🌾 Crop & Climate Lab", render_agro_suitability_view),
    "Supply Chain Analyst": ("🚚 Supply Chain & Pipeline Monitor", render_supply_chain_view),
}

ROLE_THEME_CONFIG = {
    "Commodities Trader": {
        "bg": "#fffbeb",
        "border": "#f59e0b",
        "title": "#b45309",
        "role": "#d97706",
        "focus": "Live Arbitrage, Decay Curves & Financial Risk",
    },
    "Agronomist": {
        "bg": "#f0fdf4",
        "border": "#86efac",
        "title": "#166534",
        "role": "#15803d",
        "focus": "Crop Suitability (CSI), Farm Profit & ML Yield",
    },
    "Supply Chain Analyst": {
        "bg": "#eff6ff",
        "border": "#93c5fd",
        "title": "#1e3a8a",
        "role": "#1d4ed8",
        "focus": "GPS Corridors, Sensor Health, Kafka & ESG",
    },
}

# 1. Authentication Check
if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False
    st.session_state["user"] = None

if not st.session_state["authenticated"]:
    render_auth_page()
    st.stop()

# 2. Sidebar Profile (Role-Themed)
current_user = st.session_state.get("user", {})
user_role = current_user.get("role", "Agronomist")
resolved_role = "Agronomist" if user_role == "Farm Manager" else user_role
theme = ROLE_THEME_CONFIG.get(resolved_role, ROLE_THEME_CONFIG["Agronomist"])

st.sidebar.title("🌾 AtmoSync")

st.sidebar.markdown(f"""
    <div style="background-color: {theme['bg']}; border: 1px solid {theme['border']}; border-radius: 8px; padding: 10px; margin-bottom: 10px;">
        <div style="font-weight: 600; color: {theme['title']}; font-size: 0.95rem;">👤 {current_user.get('name', 'User')}</div>
        <div style="color: {theme['role']}; font-size: 0.82rem; font-weight: 600;">🏷️ {user_role}</div>
        <div style="color: #6b7280; font-size: 0.75rem;">🏢 {current_user.get('organization', 'AtmoSync Team')}</div>
        <div style="color: #4b5563; font-size: 0.72rem; margin-top: 4px;">🎯 {theme['focus']}</div>
    </div>
""", unsafe_allow_html=True)

if st.sidebar.button("🚪 Sign Out", width="stretch"):
    st.session_state["authenticated"] = False
    st.session_state["user"] = None
    st.rerun()

# 3. Role-Based Workspace Routing
_, render_fn = ROLE_WORKSPACE_MAP.get(
    user_role, ("🌾 Crop & Climate Lab", render_agro_suitability_view)
)

st.sidebar.markdown("### 🔐 Workspace Access")
for role_name, (ws_title, _) in [
    ("Commodities Trader", ROLE_WORKSPACE_MAP["Commodities Trader"]),
    ("Agronomist", ROLE_WORKSPACE_MAP["Agronomist"]),
    ("Supply Chain Analyst", ROLE_WORKSPACE_MAP["Supply Chain Analyst"]),
]:
    if user_role == role_name or (user_role == "Farm Manager" and role_name == "Agronomist"):
        st.sidebar.success(f"🔓 **Active:** {ws_title}")
    else:
        st.sidebar.caption(f"🔒 {ws_title} *(Only for {role_name})*")

st.sidebar.divider()
st.sidebar.markdown("### 📌 Role Quick-Pulse")
if resolved_role == "Commodities Trader":
    recent_alerts = get_alert_history(limit=25)
    st.sidebar.info(f"🔔 **{len(recent_alerts)}** arbitrage alerts logged\n\nFocus: Capital protection & reroute P&L")
elif resolved_role == "Agronomist":
    st.sidebar.info(f"🌱 **{len(CROPS)}** staple crops modeled\n\nSeasons: Kharif / Rabi / Zaid\n\nML Scenarios: +1.5°C to +3.0°C")
else:
    sec_stats = GLOBAL_AUDIT_LEDGER.get_audit_summary()
    st.sidebar.info(
        f"🛡️ **{sec_stats['total_events_logged']}** RBAC events audited  \n"
        f"🚫 **{sec_stats['incidents_blocked']}** cross-role attempts blocked"
    )

st.sidebar.caption("Stack: Python IoT • Kafka Sim • Snowflake SQL • dbt • Streamlit")
st.sidebar.caption("Release v1.0.2 · Infotact Solutions")

render_fn()
