"""
AtmoSync: Micro-Climate Arbitrage Analytics
Module: views/telemetry_view.py
Description: Week 2 Day 5 baseline container route, temperature/humidity
             fluctuation, distribution, and excursion timeline dashboard tab.
"""

from pathlib import Path
import sys
from typing import Any, Dict, List

try:
    from src.climate_report import (
        generate_container_climate_matrix,
        render_markdown_climate_report,
    )
    from src.climate_telemetry import (
        COMMODITY_STORAGE_PROFILES,
        parse_telemetry_records,
    )
    from src.iot_simulator import IoTSimulator, default_fleet_configs
except ImportError:
    SRC_DIR = Path(__file__).resolve().parent.parent
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from climate_report import (
        generate_container_climate_matrix,
        render_markdown_climate_report,
    )
    from climate_telemetry import (
        COMMODITY_STORAGE_PROFILES,
        parse_telemetry_records,
    )
    from iot_simulator import IoTSimulator, default_fleet_configs


def prepare_container_telemetry_dashboard_data(
    steps: int = 24,
    interval_minutes: int = 15,
    seed: int = 2026,
) -> Dict[str, Any]:
    """
    Prepares structured Week 2 baseline container telemetry datasets and KPIs
    for dashboard rendering without requiring UI runtime dependencies.
    """
    sim = IoTSimulator(seed=seed)
    events = sim.simulate_fleet(
        default_fleet_configs(),
        steps=steps,
        interval_minutes=interval_minutes,
    )
    valid_records, rejected_records = parse_telemetry_records(events)
    matrix = generate_container_climate_matrix(valid_records, bins=6)

    container_rows = matrix["container_rows"]
    status_by_id = {row["container_id"]: row["status"] for row in container_rows}

    latest_positions: Dict[str, Dict[str, Any]] = {}
    for ev in events:
        cid = ev["container_id"]
        latest_positions[cid] = {
            "container_id": cid,
            "commodity": ev["commodity"],
            "route_name": ev["route_name"],
            "origin": ev["origin"],
            "destination": ev["destination"],
            "progress_pct": ev["progress_pct"],
            "latitude": ev["latitude"],
            "longitude": ev["longitude"],
            "temperature_c": ev["temperature_c"],
            "humidity_pct": ev["humidity_pct"],
            "compressor_status": ev["compressor_status"],
            "status": status_by_id.get(cid, "UNSPECIFIED"),
        }

    critical_count = sum(1 for r in container_rows if r["status"] == "CRITICAL")
    warning_count = sum(1 for r in container_rows if r["status"] == "WARNING")
    normal_count = sum(1 for r in container_rows if r["status"] == "NORMAL")

    kpis = {
        "total_containers": len(container_rows),
        "critical_containers": critical_count,
        "warning_containers": warning_count,
        "normal_containers": normal_count,
        "total_events": len(valid_records),
        "rejected_events": len(rejected_records),
        "mean_temp_c": matrix["overall"]["temperature_c"]["avg"],
        "mean_humidity_pct": matrix["overall"]["humidity_pct"]["avg"],
        "temp_humidity_corr": matrix["overall"]["temp_humidity_correlation"],
    }

    return {
        "kpis": kpis,
        "events": events,
        "route_points": list(latest_positions.values()),
        "matrix": matrix,
        "markdown_report": render_markdown_climate_report(matrix),
    }


def render_container_telemetry_tab(st: Any, px: Any, pd: Any) -> None:
    """Renders the Week 2 Container Telemetry & Route Baseline tab in Streamlit."""
    st.subheader("🚢 Refrigerated Container Telemetry & Baseline Routes")
    st.caption(
        "Week 2 baseline analytics tracking live simulated container corridors, "
        "temperature/humidity fluctuations, distribution profiles, and commodity safe-band excursions."
    )

    col_ctrl1, col_ctrl2 = st.columns(2)
    steps = col_ctrl1.slider("Telemetry Steps per Container", 8, 48, 24, 4, key="telemetry_steps")
    seed = col_ctrl2.number_input("Simulation Seed", min_value=1, max_value=99999, value=2026, key="telemetry_seed")

    bundle = prepare_container_telemetry_dashboard_data(steps=int(steps), seed=int(seed))
    kpis = bundle["kpis"]
    events_df = pd.DataFrame(bundle["events"])
    route_df = pd.DataFrame(bundle["route_points"])
    summary_df = pd.DataFrame(bundle["matrix"]["container_rows"])

    m = st.columns(5)
    m[0].metric("Active Containers", kpis["total_containers"])
    m[1].metric("Critical Containers", kpis["critical_containers"])
    m[2].metric("Mean Temp (°C)", f"{kpis['mean_temp_c']:.2f}")
    m[3].metric("Mean Humidity (%)", f"{kpis['mean_humidity_pct']:.1f}")
    m[4].metric("Temp-Hum Corr (r)", f"{kpis['temp_humidity_corr']}")

    left, right = st.columns(2)
    scatter_fn = getattr(px, "scatter_map", None) or px.scatter_mapbox
    route_fig = scatter_fn(
        route_df,
        lat="latitude",
        lon="longitude",
        color="status",
        size="progress_pct",
        hover_name="container_id",
        hover_data=["commodity", "route_name", "temperature_c", "humidity_pct", "compressor_status"],
        color_discrete_map={"NORMAL": "#2e7d32", "WARNING": "#f9a825", "CRITICAL": "#c62828"},
        zoom=4,
        height=420,
        title="Current Container Route Positions & Compliance Status",
    )
    route_fig.update_layout(
        **({"map_style": "open-street-map"} if hasattr(px, "scatter_map") else {"mapbox_style": "open-street-map"}),
        margin=dict(l=0, r=0, t=40, b=0),
    )
    left.plotly_chart(route_fig, width="stretch")

    temp_fig = px.line(
        events_df,
        x="timestamp",
        y="temperature_c",
        color="container_id",
        title="Container Temperature Fluctuation Timeline (°C)",
        height=420,
    )
    right.plotly_chart(temp_fig, width="stretch")

    c1, c2 = st.columns(2)
    temp_dist_df = pd.DataFrame(bundle["matrix"]["temperature_distribution"])
    temp_dist_df["range_c"] = temp_dist_df.apply(lambda r: f"{r['bin_start']:.1f}–{r['bin_end']:.1f}", axis=1)
    c1.plotly_chart(
        px.bar(temp_dist_df, x="range_c", y="count", title="Temperature Distribution (°C)"),
        width="stretch",
    )

    scatter_pts = pd.DataFrame(bundle["matrix"]["scatter_summary"]["points"])
    c2.plotly_chart(
        px.scatter(
            scatter_pts,
            x="temperature_c",
            y="humidity_pct",
            color="in_safe_band",
            hover_data=["container_id", "commodity", "timestamp"],
            title="Temperature vs. Humidity Safe-Band Compliance",
        ),
        width="stretch",
    )

    selected_commodity = st.selectbox(
        "Inspect Commodity Safe Storage Thresholds",
        list(COMMODITY_STORAGE_PROFILES.keys()),
        key="telemetry_profile_select",
    )
    st.json(COMMODITY_STORAGE_PROFILES[selected_commodity])

    st.subheader("Container Climate Health Matrix")
    st.dataframe(summary_df, width="stretch", hide_index=True)
    st.download_button(
        "⬇️ Download Week 2 Climate Report (Markdown)",
        bundle["markdown_report"],
        file_name="atmosync_week2_climate_report.md",
        mime="text/markdown",
    )
