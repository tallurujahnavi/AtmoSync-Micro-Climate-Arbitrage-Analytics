"""
AtmoSync: Commodities Trader Dashboard
Theme: Red/Amber — urgent trading decisions, spoilage arbitrage, risk management.
Unique focus: MONEY. Every screen answers "should I reroute this shipment and will I profit?"
"""

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from iot_simulator import COMMODITY_SPECS, generate_fleet_telemetry
from spoilage_arbitrage import compute_fleet_arbitrage_summary, calculate_spoilage_rate_multiplier
from tax_fuel_optimizer import STATE_APMC_CESS_RATES, compute_fiscal_arbitrage_breakdown
from monte_carlo_risk import MonteCarloConfig, simulate_spoilage_var, simulate_fleet_var
from alerts import dispatch_arbitrage_alert, get_alert_history, format_slack_block_kit_payload
from reports import generate_fleet_csv

# ── Trader colour palette (amber/red) ─────────────────────────────────────────
_TRADER_CSS = """
<style>
[data-testid="stMetricValue"] { color: #b45309 !important; font-weight: 700; }
</style>
"""


def render_cold_chain_view():
    """Commodities Trader: Spoilage Arbitrage & Reroute Decision Platform."""
    st.markdown(_TRADER_CSS, unsafe_allow_html=True)

    # ── Header ────────────────────────────────────────────────────────────────
    h1, h2 = st.columns([3, 1])
    with h1:
        st.markdown("## 💼 Commodities Trader — Arbitrage Desk")
        st.caption("Real-time spoilage risk tracking · Secondary market rerouting · Profit protection")
    with h2:
        if st.button("🔄 Refresh Fleet Feed", width="stretch"):
            st.session_state.pop("fleet_data", None)
            st.session_state.pop("rerouted_containers", None)
            st.toast("Fleet telemetry & market prices refreshed!")

    # ── Session state ─────────────────────────────────────────────────────────
    if "fleet_data" not in st.session_state:
        st.session_state["fleet_data"] = generate_fleet_telemetry(num_containers=8)
    if "rerouted_containers" not in st.session_state:
        st.session_state["rerouted_containers"] = set()

    fleet_df = compute_fleet_arbitrage_summary(st.session_state["fleet_data"])
    at_risk = fleet_df[fleet_df["action_decision"].str.contains("REROUTE")]

    # ── KPI strip ─────────────────────────────────────────────────────────────
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Active Shipments", len(fleet_df))
    k2.metric("🚨 Needs Reroute", len(at_risk),
              delta=f"{len(at_risk)} containers" if at_risk.empty is False else "All clear",
              delta_color="inverse" if not at_risk.empty else "normal")
    k3.metric("Total Cargo Value", f"${fleet_df['cargo_value_usd'].sum():,.0f}")
    k4.metric("💰 Profit Saveable", f"${fleet_df['spoilage_arbitrage_gain_usd'].sum():,.0f}")
    k5.metric("Avg Shelf Life Left", f"{fleet_df['hours_remaining_shelf_life'].mean():.0f} hrs")

    st.divider()

    # ── Tabs ──────────────────────────────────────────────────────────────────
    t1, t2, t3, t4, t5 = st.tabs([
        "🚨 Live Arbitrage & Reroute",
        "📉 Shelf-Life Decay Curve",
        "💰 Profit & Transport Cost",
        "🎲 Delay & Heatwave Risk Sim",
        "🔔 Alerts & History",
    ])

    # ── Tab 1: Live Arbitrage Decision Table ──────────────────────────────────
    with t1:
        st.markdown("### 🚨 Spoilage Arbitrage — Reroute Decision Table")
        st.info("🔑 **How to read this:** Compare 'Main Market Return' vs 'Backup Market Net'. If Backup > Main, approve the reroute.", icon="💡")

        fc1, fc2 = st.columns(2)
        comm_opts = ["All Commodities"] + sorted(fleet_df["commodity"].unique().tolist())
        sel_comm = fc1.selectbox("Filter by Commodity", comm_opts, key="trader_comm_filter")
        sel_status = fc2.selectbox(
            "Filter by Decision",
            ["All Shipments", "Reroute Recommended Only", "Safe on Primary Route"],
            key="trader_decision_filter",
        )

        filtered_fleet = fleet_df.copy()
        if sel_comm != "All Commodities":
            filtered_fleet = filtered_fleet[filtered_fleet["commodity"] == sel_comm]
        if sel_status == "Reroute Recommended Only":
            filtered_fleet = filtered_fleet[filtered_fleet["action_decision"].str.contains("REROUTE")]
        elif sel_status == "Safe on Primary Route":
            filtered_fleet = filtered_fleet[~filtered_fleet["action_decision"].str.contains("REROUTE")]

        display_df = filtered_fleet[[
            "container_id", "commodity", "origin", "primary_destination", "secondary_destination",
            "internal_temp_celsius", "hours_remaining_shelf_life", "hours_to_primary_market",
            "primary_realized_value_usd", "secondary_net_value_usd",
            "spoilage_arbitrage_gain_usd", "action_decision",
        ]].round(2).rename(columns={
            "container_id": "Container", "commodity": "Commodity",
            "origin": "Origin", "primary_destination": "Main Market",
            "secondary_destination": "Backup Market",
            "internal_temp_celsius": "Temp °C",
            "hours_remaining_shelf_life": "Shelf Life (hrs)",
            "hours_to_primary_market": "Time to Main (hrs)",
            "primary_realized_value_usd": "Main Return ($)",
            "secondary_net_value_usd": "Backup Net ($)",
            "spoilage_arbitrage_gain_usd": "Profit Saved ($)",
            "action_decision": "Decision",
        })

        st.dataframe(display_df, width="stretch", hide_index=True)

        if not at_risk.empty:
            st.divider()
            st.markdown("#### ⚡ Approve a Reroute")
            approved_set = st.session_state["rerouted_containers"]
            if approved_set:
                st.success(f"📦 Approved this session ({len(approved_set)}): {', '.join(sorted(approved_set))}")
            target_id = st.selectbox("Select container to reroute", at_risk["container_id"].tolist())
            row = at_risk[at_risk["container_id"] == target_id].iloc[0]

            col_info, col_act = st.columns([2, 1])
            with col_info:
                st.warning(f"⚠️ **{row['container_id']} ({row['commodity']})**: {row['recommendation']}")
                st.markdown(f"""
| Field | Value |
|---|---|
| Spoilage Speed | **{row['spoilage_rate_multiplier']}x** normal rate |
| Shelf Life Left | `{row['hours_remaining_shelf_life']} hrs` |
| Time to Main Market | `{row['hours_to_primary_market']} hrs` |
""")
                st.error(f"❌ Stay on route → Main Market: **${row['primary_realized_value_usd']:,.2f}**")
                st.success(f"✅ Divert now → Backup Market: **${row['secondary_net_value_usd']:,.2f}**")
            with col_act:
                st.metric("Net Profit Saved", f"${row['spoilage_arbitrage_gain_usd']:,.2f}")
                if target_id in st.session_state["rerouted_containers"]:
                    st.success("✅ REROUTE APPROVED")
                else:
                    if st.button(f"⚡ Approve Reroute → {row['secondary_destination']}",
                                 type="primary", width="stretch"):
                        st.session_state["rerouted_containers"].add(target_id)
                        st.balloons()
                        st.rerun()
        else:
            st.success("✅ All shipments have enough shelf life to reach their primary market safely.")

        # ── Export Section ────────────────────────────────────────────────────
        st.divider()
        st.markdown("#### 📥 Export Arbitrage Data")
        ex1, ex2 = st.columns(2)
        with ex1:
            csv_data = display_df.to_csv(index=False)
            st.download_button(
                "📥 Download Arbitrage Table (.csv)",
                data=csv_data,
                file_name="atmosync_arbitrage_decisions.csv",
                mime="text/csv",
                width="stretch",
            )
        with ex2:
            full_csv = generate_fleet_csv(fleet_df)
            st.download_button(
                "📥 Download Full Fleet Data (.csv)",
                data=full_csv,
                file_name="atmosync_fleet_telemetry.csv",
                mime="text/csv",
                width="stretch",
            )

    # ── Tab 2: Shelf-Life Decay Curve ─────────────────────────────────────────
    with t2:
        st.markdown("### 📉 Shelf-Life Decay Simulator")
        st.info("Adjust temperature & humidity to see how fast freshness drops. The red line is the market rejection point.", icon="🌡️")

        c1, c2, c3 = st.columns(3)
        commodity = c1.selectbox("Commodity", list(COMMODITY_SPECS.keys()))
        specs = COMMODITY_SPECS[commodity]
        ideal_t = specs["ideal_temp_c"][1]
        base_hrs = specs["base_shelf_life_hours"]
        sim_temp = c2.slider("Container Temp (°C)", 0.0, 35.0, float(round(ideal_t + 9, 1)), 0.5)
        sim_hum = c3.slider("Humidity (%)", 40, 100, 88)

        mult = calculate_spoilage_rate_multiplier(commodity, sim_temp, float(sim_hum))
        rem_hrs = round(base_hrs / max(mult, 1.0), 1)

        m1, m2, m3 = st.columns(3)
        m1.metric("Normal Shelf Life", f"{base_hrs:.0f} hrs", delta=f"Ideal: {specs['ideal_temp_c'][0]}–{ideal_t}°C")
        m2.metric("Spoilage Speed", f"{mult}x", delta="faster than normal" if mult > 1 else "normal")
        m3.metric("Actual Shelf Life Now", f"{rem_hrs} hrs",
                  delta=f"{rem_hrs - base_hrs:.1f} hrs", delta_color="inverse")

        hrs = np.linspace(0, base_hrs, 80)
        df_decay = pd.DataFrame({
            "Hours in Transit": np.concatenate([hrs, hrs]),
            "Freshness Quality (%)": np.concatenate([
                np.clip(100 - (hrs / base_hrs) * 100, 0, 100),
                np.clip(100 - (hrs / (base_hrs / max(mult, 1.0))) * 100, 0, 100),
            ]),
            "Condition": [f"Ideal Cooling ({ideal_t}°C)"] * 80 + [f"Actual ({sim_temp}°C)"] * 80,
        })
        fig = px.line(df_decay, x="Hours in Transit", y="Freshness Quality (%)", color="Condition",
                      color_discrete_sequence=["#16a34a", "#dc2626"])
        fig.add_hline(y=20, line_dash="dash", line_color="#b45309",
                      annotation_text="Market Rejection Limit (20%)")
        fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.02))
        st.plotly_chart(fig, width="stretch")

    # ── Tab 3: Profit & Transport Cost ────────────────────────────────────────
    with t3:
        st.markdown("### 💰 Net Profit After Fuel, Tolls & Market Fees")
        st.info("See exactly how much profit remains after diesel, highway tolls, state market fees, and carbon levy.", icon="📊")

        r1, r2, r3 = st.columns(3)
        cid = r1.selectbox("Container", fleet_df["container_id"].tolist())
        sel = fleet_df[fleet_df["container_id"] == cid].iloc[0]
        state = r2.selectbox("Backup Market State", [k for k in STATE_APMC_CESS_RATES if k != "Default"])
        fuel_mult = r3.slider("Diesel Price Multiplier", 0.85, 1.50, 1.05, 0.05)

        fiscal = compute_fiscal_arbitrage_breakdown(
            container_id=cid,
            target_market=str(sel.get("secondary_destination", "Regional Mandi")),
            target_state=state,
            distance_km=float(sel.get("dist_to_secondary_km", 120.0)),
            gross_salvage_usd=float(sel.get("secondary_net_value_usd", 25000.0)),
            fuel_surcharge_multiplier=fuel_mult,
        )

        f1, f2, f3, f4 = st.columns(4)
        f1.metric("Backup Market Sale", f"${fiscal.gross_salvage_value_usd:,.2f}")
        f2.metric("Total Deductions", f"${fiscal.total_transit_deductions_usd:,.2f}")
        f3.metric("Net Profit", f"${fiscal.net_realized_arbitrage_usd:,.2f}")
        f4.metric("Margin Retained", f"{fiscal.margin_retention_pct}%")

        cost_df = pd.DataFrame({
            "Expense": ["Diesel Fuel", "Highway Tolls", f"APMC Fee ({state})", "Carbon Levy"],
            "Cost ($ USD)": [fiscal.fuel_cost_usd, fiscal.toll_fees_usd,
                             fiscal.apmc_mandi_cess_usd, fiscal.carbon_tax_levy_usd],
        })
        fig2 = px.bar(cost_df, x="Expense", y="Cost ($ USD)", color="Expense",
                      color_discrete_sequence=["#dc2626", "#f97316", "#eab308", "#84cc16"],
                      title=f"Reroute Cost Breakdown — {cid}")
        fig2.update_layout(showlegend=False)
        st.plotly_chart(fig2, width="stretch")

    # ── Tab 4: Delay & Heatwave Risk Simulator ────────────────────────────────
    with t4:
        st.markdown("### 🎲 Delay & Heatwave Loss Simulator")
        st.info("Runs 1,000 trip simulations with random weather spikes to estimate average and worst-case losses.", icon="⛈️")

        s1, s2, s3, s4 = st.columns(4)
        mc_comm = s1.selectbox("Commodity", list(COMMODITY_SPECS.keys()), key="mc_c")
        mc_val = s2.number_input("Cargo Value ($)", 5000, 250000, 45000, 5000)
        mc_hrs = s3.slider("Route Duration (hrs)", 12, 120, 48, 4)
        mc_heat = s4.slider("Heatwave Chance (%)", 0, 50, 12, 2) / 100.0

        mc_res = simulate_spoilage_var(MonteCarloConfig(
            commodity=mc_comm, cargo_value_usd=float(mc_val),
            transit_hours=float(mc_hrs),
            ambient_mean_c=COMMODITY_SPECS[mc_comm]["ideal_temp_c"][1] + 2.5,
            heatwave_prob=mc_heat, n_simulations=1000,
        ))

        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Spoilage Probability", f"{mc_res.spoilage_probability_pct}%",
                  delta=f"Risk: {mc_res.risk_tier}")
        r2.metric("Avg Expected Loss", f"${mc_res.expected_loss_usd:,.0f}")
        r3.metric("Worst-Case (95%)", f"${mc_res.var_95_usd:,.0f}")
        r4.metric("Pre-Cool Advised", f"{mc_res.recommended_precool_hours} hrs")

        fig3 = px.histogram(
            x=mc_res.simulated_losses_usd, nbins=30,
            title=f"Loss Distribution — 1,000 Simulated Trips ({mc_comm})",
            labels={"x": "Estimated Loss ($)", "y": "Number of Trips"},
            color_discrete_sequence=["#dc2626"],
        )
        fig3.add_vline(x=mc_res.var_95_usd, line_dash="dash", line_color="#1e40af",
                       annotation_text="95% Worst-Case")
        st.plotly_chart(fig3, width="stretch")

        fleet_var = simulate_fleet_var(fleet_df, n_simulations=300)
        fv1, fv2, fv3 = st.columns(3)
        fv1.metric("Fleet Avg Risk Loss", f"${fleet_var['portfolio_expected_loss_usd']:,.0f}")
        fv2.metric("Fleet 95% Worst-Case", f"${fleet_var['portfolio_var_95_usd']:,.0f}")
        fv3.metric("Highest Risk Container", fleet_var["highest_risk_container"] or "N/A")

    # ── Tab 5: Alerts & History ───────────────────────────────────────────────
    with t5:
        st.markdown("### 🔔 Automated Slack & Email Alerts")
        st.info("Trigger instant Slack/Email notifications when a container crosses spoilage thresholds.", icon="📡")

        if not at_risk.empty:
            tgt = at_risk.iloc[0]
            st.warning(f"Top alert: **{tgt['container_id']} ({tgt['commodity']})** — Potential saving: **${tgt['spoilage_arbitrage_gain_usd']:,.2f}**")
            a1, a2 = st.columns(2)
            with a1:
                if st.button("🚀 Send Slack Alert", type="primary", width="stretch"):
                    res = dispatch_arbitrage_alert(tgt.to_dict(), tgt.to_dict(), channel="slack")
                    st.success(f"✅ Slack alert sent (ID: {res['alert_id']})")
            with a2:
                if st.button("📧 Send Email Alert", width="stretch"):
                    res = dispatch_arbitrage_alert(tgt.to_dict(), tgt.to_dict(), channel="email")
                    st.success(f"✅ Email delivered (ID: {res['alert_id']})")

            with st.expander("📋 Preview Slack Payload (JSON)"):
                st.json(format_slack_block_kit_payload(tgt.to_dict(), tgt.to_dict()))
        else:
            st.success("✅ No active spoilage alerts — all containers within safe limits.")

        history = get_alert_history(limit=8)
        if history:
            st.markdown("#### 📜 Alert History")
            hist_df = pd.DataFrame(history)[[
                "alert_id", "dispatched_at", "container_id",
                "commodity", "arbitrage_gain_usd", "target_diversion", "status"
            ]]
            st.dataframe(hist_df, width="stretch", hide_index=True)
            st.download_button(
                "📥 Download Alert History (.csv)",
                data=hist_df.to_csv(index=False),
                file_name="atmosync_alert_history.csv",
                mime="text/csv",
                width="stretch",
            )
