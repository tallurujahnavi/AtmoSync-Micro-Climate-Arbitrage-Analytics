"""
AtmoSync: Login & Role Selection View
Clean two-column sign-in portal — no raw HTML rendering issues.
"""

import streamlit as st
from auth import authenticate_user, register_user, get_demo_accounts, ROLES

_ROLE_ICONS = {
    "Commodities Trader": "💼",
    "Agronomist": "🌾",
    "Supply Chain Analyst": "🚚",
}

_HIDE_SIDEBAR_CSS = """
<style>
section[data-testid="stSidebar"] { display: none; }
div[data-testid="collapsedControl"] { display: none; }
.block-container { padding-top: 2rem !important; max-width: 1100px !important; }
</style>
"""


def _complete_login(user_data: dict):
    st.session_state["authenticated"] = True
    st.session_state["user"] = user_data
    st.rerun()


def render_auth_page():
    """Renders the AtmoSync login portal."""
    st.markdown(_HIDE_SIDEBAR_CSS, unsafe_allow_html=True)

    col_left, col_right = st.columns([1.1, 1.0], gap="large")

    # ── Left: Branding panel ──────────────────────────────────────────────────
    with col_left:
        st.markdown("## 🌾 AtmoSync")
        st.markdown("**Smart Micro-Climate Monitoring & Spoilage Arbitrage Platform**")
        st.markdown(
            "Track container conditions in transit, estimate crop shelf life, "
            "and compare secondary market rerouting options before perishable food spoils."
        )
        st.divider()

        st.markdown("#### Three Dedicated Workspaces")

        with st.container(border=True):
            st.markdown("💼 **Commodities Trader**")
            st.caption("Monitor spoilage risk, approve container reroutes, check transport costs, run risk simulations, and send alerts.")

        with st.container(border=True):
            st.markdown("🌾 **Agronomist**")
            st.caption("Evaluate Crop Suitability Index (0–100) across regions, compare farm profit, and forecast yield under climate change.")

        with st.container(border=True):
            st.markdown("🚚 **Supply Chain Analyst**")
            st.caption("Track GPS routes, monitor IoT sensor health, audit the Kafka→Snowflake→dbt pipeline, and download compliance reports.")

        st.caption("👥 **Team:** Jahnavi Talluru (Lead), Sasi & Bushra · 19 Analytics Modules · Strict RBAC")
        st.caption("⚠️ All IoT telemetry and market feeds are simulated for academic demonstration.")

    # ── Right: Sign-in card ───────────────────────────────────────────────────
    with col_right:
        with st.container(border=True):
            st.markdown("### 🔐 Sign In to AtmoSync")
            st.caption("Enter your credentials or use a one-click demo below.")

            tab_login, tab_reg = st.tabs(["🔑 Sign In", "📝 Create Account"])

            with tab_login:
                with st.form("login_form"):
                    email = st.text_input("Work Email", placeholder="e.g. trader@infotact.in")
                    password = st.text_input("Password", type="password", placeholder="Enter your password")
                    if st.form_submit_button("Sign In →", type="primary", width="stretch"):
                        if email.strip() and password.strip():
                            ok, user_data, msg = authenticate_user(email, password)
                            if ok:
                                _complete_login(user_data)
                            else:
                                st.error(f"❌ {msg}")
                        else:
                            st.warning("Please enter your email and password.")

                st.markdown("##### ⚡ Quick Demo Login")
                for idx, (label, info) in enumerate(get_demo_accounts().items()):
                    icon = _ROLE_ICONS.get(info["role"], "👤")
                    with st.expander(f"{icon} {label}"):
                        st.caption(f"Email: `{info['email']}` | Pass: `{info['password']}`")
                        st.caption(info["desc"])
                        if st.button(f"Enter as {info['role']}", key=f"demo_{idx}", width="stretch"):
                            ok, user_data, msg = authenticate_user(info["email"], info["password"])
                            if ok:
                                _complete_login(user_data)
                            else:
                                st.error(msg)

            with tab_reg:
                with st.form("register_form"):
                    name = st.text_input("Full Name", placeholder="e.g. Priya Sharma")
                    reg_email = st.text_input("Email Address", placeholder="priya@atmosync.org")
                    c1, c2 = st.columns(2)
                    with c1:
                        reg_pass = st.text_input("Password", type="password", placeholder="Min 4 chars")
                    with c2:
                        reg_pass_confirm = st.text_input("Confirm Password", type="password", placeholder="Re-enter")
                    role = st.selectbox("Select Role", list(ROLES.keys()))
                    org = st.text_input("Team / Organization", placeholder="AtmoSync Project Team")
                    if st.form_submit_button("Create Account", type="primary", width="stretch"):
                        if not (name.strip() and reg_email.strip() and reg_pass.strip()):
                            st.warning("Please fill in name, email and password.")
                        elif reg_pass != reg_pass_confirm:
                            st.error("Passwords do not match.")
                        else:
                            ok, msg = register_user(name, reg_email, reg_pass, role, org)
                            if ok:
                                st.success(f"✅ {msg} Switch to Sign In tab.")
                            else:
                                st.error(f"❌ {msg}")
