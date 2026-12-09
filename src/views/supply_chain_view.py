"""
AtmoSync: Supply Chain Analyst — Operations & Pipeline Monitor
Theme: Blue — systems, infrastructure, data integrity, compliance.
Unique focus: OPERATIONS. Every screen answers "is the pipeline healthy and are our trucks on route?"
"""

import pandas as pd
import plotly.express as px
import streamlit as st

from iot_simulator import generate_fleet_telemetry
from spoilage_arbitrage import compute_fleet_arbitrage_summary
from geofencing import audit_fleet_geofencing, FREIGHT_CORRIDORS
from sensor_calibration import calibrate_fleet_telemetry
from kafka_pipeline import run_pipeline_benchmark
from profiler import audit_pipeline_sla_benchmarks
from data_quality import audit_dataset_quality, validate_telemetry_packet
from esg_sustainability import compute_fleet_esg_summary, generate_esg_executive_report
from reports import generate_fleet_csv, generate_audit_report
from audit_logger import GLOBAL_AUDIT_LEDGER, authorize_action

_SC_CSS = """
<style>
[data-testid="stMetricValue"] { color: #1d4ed8 !important; font-weight: 700; }
</style>
"""


def render_supply_chain_view():
    """Supply Chain Analyst: GPS routes, IoT health, Kafka pipeline, ESG, reports."""
    st.markdown(_SC_CSS, unsafe_allow_html=True)

    # ── Header ────────────────────────────────────────────────────────────────
    h1, h2 = st.columns([3, 1])
    with h1:
        st.markdown("## 🚚 Supply Chain Analyst — Operations Monitor")
        st.caption("GPS route compliance · IoT sensor health · Kafka→Snowflake→dbt pipeline · Sustainability reporting")
    with h2:
        if st.button("🔄 Refresh GPS & Sensor Feed", width="stretch"):
            st.session_state.pop("fleet_data", None)
            st.toast("GPS feed and IoT sensor stream updated!")

    # ── Session state ─────────────────────────────────────────────────────────
    if "fleet_data" not in st.session_state:
        st.session_state["fleet_data"] = generate_fleet_telemetry(num_containers=8)

    fleet_df = compute_fleet_arbitrage_summary(st.session_state["fleet_data"])
    geo_results, geo_summary = audit_fleet_geofencing(fleet_df)
    calibrated_df, cal_audit = calibrate_fleet_telemetry(fleet_df)
    dq_scorecard = audit_dataset_quality(fleet_df)

    # ── KPI strip ─────────────────────────────────────────────────────────────
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Tracked Containers", len(fleet_df))
    k2.metric("Route Compliance",
              f"{geo_summary['compliance_rate_pct']}%",
              delta=f"{geo_summary['breach_count']} off-route" if geo_summary["breach_count"] else "All on route",
              delta_color="inverse" if geo_summary["breach_count"] else "normal")
    k3.metric("Sensor Health", f"{cal_audit['mean_confidence_score'] * 100:.0f}%")
    k4.metric("Clean Data Rate", f"{dq_scorecard.data_quality_score_pct}%",
              delta=f"{dq_scorecard.quarantined_records_count} rejected",
              delta_color="inverse" if dq_scorecard.quarantined_records_count else "normal")
    k5.metric("False Alarms Avoided", cal_audit["false_positives_prevented"])

    st.divider()

    # ── Tabs ──────────────────────────────────────────────────────────────────
    t1, t2, t3, t4, t5 = st.tabs([
        "🗺️ Live GPS Route Check",
        "🌡️ IoT Sensor Health",
        "⚙️ Kafka→Snowflake→dbt",
        "🌱 ESG & Carbon Impact",
        "📋 Reports & Audit Log",
    ])

    # ── Tab 1: GPS Route Check ────────────────────────────────────────────────
    with t1:
        st.markdown("### 🗺️ Live Container GPS Map & Highway Corridor Compliance")
        st.info(
            f"Each truck must stay within **35 km** of its assigned freight corridor "
            f"({', '.join(list(FREIGHT_CORRIDORS.keys())[:4])}…). "
            "Off-route containers are flagged for intervention.",
            icon="🛣️"
        )

        geo_rows = [{
            "Container": g.container_id,
            "Corridor": g.corridor_name,
            "Off-Route (km)": g.cross_track_deviation_km,
            "Status": g.status,
            "Compliant": "✅ Yes" if g.is_compliant else "❌ Off-Route",
            "Action": g.recommendation,
        } for g in geo_results]

        gdf = pd.DataFrame(geo_rows)
        fc1, fc2 = st.columns(2)
        corridor_opts = ["All Corridors"] + sorted(gdf["Corridor"].unique().tolist())
        sel_corridor = fc1.selectbox("Filter by Assigned Corridor", corridor_opts, key="sc_corridor_filter")
        sel_comp = fc2.selectbox(
            "Filter by Route Status",
            ["All Containers", "Off-Route Only", "Compliant Only"],
            key="sc_compliance_filter",
        )

        filtered_gdf = gdf.copy()
        if sel_corridor != "All Corridors":
            filtered_gdf = filtered_gdf[filtered_gdf["Corridor"] == sel_corridor]
        if sel_comp == "Off-Route Only":
            filtered_gdf = filtered_gdf[filtered_gdf["Compliant"] == "❌ Off-Route"]
        elif sel_comp == "Compliant Only":
            filtered_gdf = filtered_gdf[filtered_gdf["Compliant"] == "✅ Yes"]

        map_df = fleet_df[fleet_df["container_id"].isin(filtered_gdf["Container"])]
        if not map_df.empty:
            scatter_fn = getattr(px, "scatter_map", None) or px.scatter_mapbox
            fig_map = scatter_fn(
                map_df, lat="current_latitude", lon="current_longitude",
                color="origin", size="cargo_tonnage", hover_name="container_id",
                hover_data=["commodity", "primary_destination", "dist_to_secondary_km"],
                zoom=4.5, height=460,
            )
            key = "map_style" if hasattr(px, "scatter_map") else "mapbox_style"
            fig_map.update_layout(**{key: "open-street-map"}, margin=dict(l=0, r=0, t=20, b=0))
            st.plotly_chart(fig_map, width="stretch")
        else:
            st.info("No containers match the current corridor/status filter on the map.")

        st.dataframe(filtered_gdf, width="stretch", hide_index=True)

        breaches = filtered_gdf[filtered_gdf["Compliant"] == "❌ Off-Route"]
        if not breaches.empty:
            st.error(f"⚠️ {len(breaches)} container(s) off their assigned highway corridor!")
        else:
            st.success("✅ All containers are within their assigned freight corridors.")

    # ── Tab 2: IoT Sensor Health ──────────────────────────────────────────────
    with t2:
        st.markdown("### 🌡️ IoT Sensor Noise Filtering & Drift Detection")
        st.info(
            "Road vibration (>1.2g) and temperature sensor drift are automatically filtered "
            "to prevent false spoilage alerts reaching the Trader dashboard.",
            icon="🔧"
        )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Signal Accuracy", f"{cal_audit['mean_confidence_score'] * 100:.0f}%")
        m2.metric("Vibration Events Filtered", cal_audit["vibration_damped_count"])
        m3.metric("Sensor Drift Corrected", cal_audit["drift_detected_count"])
        m4.metric("False Alarms Blocked", cal_audit["false_positives_prevented"])

        fig_cal = px.bar(
            calibrated_df, x="container_id",
            y=["internal_temp_celsius", "calibrated_temp_celsius"],
            barmode="group",
            title="Raw Sensor Reading vs. Cleaned Temperature (°C)",
            labels={"container_id": "Container", "value": "Temperature (°C)", "variable": "Reading"},
            color_discrete_map={
                "internal_temp_celsius": "#f97316",
                "calibrated_temp_celsius": "#2563eb",
            },
        )
        st.plotly_chart(fig_cal, width="stretch")

        cal_cols = [
            "container_id", "commodity", "internal_temp_celsius", "calibrated_temp_celsius",
            "vibration_g", "vibration_damped", "drift_detected", "sensor_health", "telemetry_confidence",
        ]
        st.dataframe(
            calibrated_df[[c for c in cal_cols if c in calibrated_df.columns]].round(2),
            width="stretch", hide_index=True,
        )

    # ── Tab 3: Kafka→Snowflake→dbt Pipeline ───────────────────────────────────
    with t3:
        st.markdown("### ⚙️ Data Pipeline Health Monitor: Kafka → Snowflake → dbt")
        st.info(
            "Test real streaming throughput, SQL model latency, and bad-packet rejection "
            "before data reaches the analyst dashboards.",
            icon="🔁"
        )

        p1, p2 = st.columns(2)
        with p1:
            st.markdown("**Kafka Streaming Benchmark**")
            st.caption("Streams 500 simulated IoT events and measures throughput & consumer lag.")
            if st.button("🚀 Run Kafka Stream Test (500 events)", type="primary", width="stretch"):
                bench = run_pipeline_benchmark(events_to_stream=500)
                b1, b2, b3 = st.columns(3)
                b1.metric("Throughput", f"{bench['overall_throughput_events_per_sec']:,} msg/s")
                b2.metric("Consumer Lag", f"{bench['final_consumer_lag']} msg")
                b3.metric("Rows Loaded", bench["events_landed_in_dwh"])
                st.success(f"✅ Grade: **{bench['validation_grade']}** — completed in {bench['total_elapsed_seconds']}s")

        with p2:
            st.markdown("**dbt / Python Model Latency**")
            st.caption("Runs 50 spoilage and geospatial calculations and checks SLA compliance (<10ms).")
            if st.button("⏱️ Run SLA Latency Check (50 runs)", width="stretch"):
                sla = audit_pipeline_sla_benchmarks(num_runs=50)
                s1, s2, s3 = st.columns(3)
                s1.metric("Spoilage Model", f"{sla['kinetics_avg_latency_ms']} ms",
                          delta="✅ SLA met" if sla["kinetics_sla_compliant"] else "❌ Slow")
                s2.metric("Geospatial Calc", f"{sla['geospatial_avg_latency_ms']} ms",
                          delta="✅ SLA met" if sla["geospatial_sla_compliant"] else "❌ Slow")
                s3.metric("Status", sla["system_status"])

        st.divider()
        st.markdown("#### 🧹 Data Quality & Faulty Packet Rejection")
        dq1, dq2, dq3 = st.columns(3)
        dq1.metric("Packets Checked", dq_scorecard.total_records_checked)
        dq2.metric("Valid Packets", dq_scorecard.clean_records_count)
        dq3.metric("Quarantined", dq_scorecard.quarantined_records_count)

        st.markdown("#### 🔬 Test a Faulty Sensor Reading")
        st.caption("Simulate what happens when a broken IoT unit sends out-of-range data.")
        tc1, tc2, tc3 = st.columns(3)
        t_temp = tc1.number_input("Sensor Temp (°C)", -100.0, 200.0, 95.0, step=1.0)
        t_hum = tc2.number_input("Humidity (%)", -10.0, 150.0, 85.0, step=1.0)
        t_ton = tc3.number_input("Cargo Weight (Tonnes)", -10.0, 50.0, 18.0, step=0.5)
        pkt = validate_telemetry_packet({
            "container_id": "TEST-01", "commodity": "Hass Avocados",
            "internal_temp_celsius": t_temp, "internal_humidity_percent": t_hum,
            "vibration_g": 0.4, "cargo_tonnage": t_ton, "cargo_value_usd": 35000.0,
        })
        if pkt.is_valid:
            st.success("✅ Valid reading — accepted into Snowflake raw table.")
        else:
            st.error(f"🚫 Rejected to Error Queue! Violations: `{'  |  '.join(pkt.violations)}`")

    # ── Tab 4: ESG & Carbon Impact ────────────────────────────────────────────
    with t4:
        st.markdown("### 🌱 Food Waste Prevention & Carbon Footprint")
        st.info(
            "Measures how many tonnes of food and CO₂ emissions are avoided "
            "by rerouting containers before they spoil.",
            icon="♻️"
        )

        esg = compute_fleet_esg_summary(fleet_df)
        e1, e2, e3, e4 = st.columns(4)
        e1.metric("🥬 Food Saved", f"{esg.total_food_saved_tonnes:,.1f} tonnes")
        e2.metric("🌍 Net CO₂ Saved", f"{esg.net_carbon_saved_co2e_tonnes:,.1f} t CO₂e",
                  delta=f"${esg.total_carbon_credit_value_usd:,.2f} credit value")
        e3.metric("🏆 ESG Score", f"{esg.fleet_esg_score} / 100")
        e4.metric("Rating", esg.esg_tier)

        chart_df = pd.DataFrame({
            "Impact Category": [
                "Food-Waste Emissions Avoided",
                "Extra Reroute Fuel Used",
                "Net CO₂ Benefit",
            ],
            "Tonnes CO₂e": [
                esg.total_avoided_methane_co2e_tonnes,
                esg.total_transit_emissions_co2e_tonnes,
                esg.net_carbon_saved_co2e_tonnes,
            ],
        })
        st.plotly_chart(
            px.bar(chart_df, x="Impact Category", y="Tonnes CO₂e", color="Impact Category",
                   color_discrete_sequence=["#16a34a", "#dc2626", "#2563eb"],
                   title="Carbon Emissions: Avoided vs Reroute Fuel (t CO₂e)"),
            width="stretch",
        )
        st.download_button(
            "📜 Download Sustainability Report (.md)",
            data=generate_esg_executive_report(esg),
            file_name="atmosync_esg_report.md",
            mime="text/markdown",
            width="stretch",
        )

    # ── Tab 5: Reports & Audit Log ────────────────────────────────────────────
    with t5:
        st.markdown("### 📋 Fleet Reports & Role-Based Access Audit")
        st.info(
            "Download container data and audit reports. The access log verifies "
            "that only authorised roles can perform sensitive actions.",
            icon="🔐"
        )

        audit = generate_audit_report(fleet_df, auditor_name="Supply Chain Analyst")
        fleet_csv = generate_fleet_csv(fleet_df)

        st.markdown(f"**Report ID:** `{audit['report_id']}`  |  "
                    f"**Integrity Hash:** `{audit['integrity_hash'][:20]}…`")

        d1, d2 = st.columns(2)
        d1.download_button(
            "📥 Download Container Data (.csv)",
            data=fleet_csv,
            file_name=f"atmosync_fleet_{audit['report_id']}.csv",
            mime="text/csv",
            width="stretch",
        )
        d2.download_button(
            "📜 Download Audit Summary (.md)",
            data=audit["markdown_content"],
            file_name=f"{audit['report_id']}_summary.md",
            mime="text/markdown",
            width="stretch",
        )

        st.divider()
        st.markdown("#### 🔐 RBAC Access Control Test")
        st.caption(
            "Demonstrates that Supply Chain Analysts can export reports "
            "but cannot approve Trader reroutes."
        )
        user_email = st.session_state.get("user", {}).get("email", "anita@atmosync.org")
        user_role = st.session_state.get("user", {}).get("role", "Supply Chain Analyst")

        c1, c2 = st.columns(2)
        if c1.button("✅ Test: Export Compliance Report (Allowed)", width="stretch"):
            authorize_action(user_email, user_role, "EXPORT_COMPLIANCE_REPORT",
                             audit["report_id"], "Supply Chain Analyst")
            st.success("✅ Action permitted and logged.")
        if c2.button("🚫 Test: Approve Trader Reroute (Blocked)", width="stretch"):
            authorize_action(user_email, user_role, "EXECUTE_TRADER_REROUTE",
                             "CONT-001", "Commodities Trader")
            st.error("🚫 Action blocked — Trader-only permission required.")

        summary = GLOBAL_AUDIT_LEDGER.get_audit_summary()
        st.markdown(f"""
| Logged Actions | Blocked Attempts | Chain Integrity |
|---|---|---|
| **{summary['total_events_logged']}** | **{summary['incidents_blocked']}** | **{'✅ Verified' if summary['chain_integrity_verified'] else '❌ Tampered'}** |
""")

        recent_events = GLOBAL_AUDIT_LEDGER.get_recent_events(limit=8)
        if recent_events:
            st.markdown("##### 📜 Recent Cryptographically Chained Audit Events")
            st.dataframe(pd.DataFrame(recent_events), width="stretch", hide_index=True)
