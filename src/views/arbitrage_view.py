"""
AtmoSync: Micro-Climate Arbitrage Analytics
Module: views/arbitrage_view.py
Description: Week 3 Day 5 Core Spoilage Arbitrage dashboard tab showing
             At-Risk Containers, net arbitrage gain metrics, recommended
             secondary markets, and remaining shelf-life countdown bars.
"""

from dataclasses import asdict
from pathlib import Path
import sys
from typing import Any, Dict, List

try:
    from src.climate_telemetry import parse_telemetry_records
    from src.iot_simulator import IoTSimulator, default_fleet_configs
    from src.reroute_optimizer import build_fleet_arbitrage_report
    from src.spoilage_engine import SPOILAGE_PARAMS, compute_fleet_spoilage
    from src.warehouse_loader import load_commodity_pricing
except ImportError:
    SRC_DIR = Path(__file__).resolve().parent.parent
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from climate_telemetry import parse_telemetry_records
    from iot_simulator import IoTSimulator, default_fleet_configs
    from reroute_optimizer import build_fleet_arbitrage_report
    from spoilage_engine import SPOILAGE_PARAMS, compute_fleet_spoilage
    from warehouse_loader import load_commodity_pricing


def prepare_spoilage_arbitrage_dashboard_data(
    steps: int = 24,
    interval_minutes: int = 15,
    seed: int = 2026,
) -> Dict[str, Any]:
    """
    Prepares structured Week 3 Spoilage Arbitrage datasets and KPIs for
    dashboard rendering without requiring UI runtime dependencies.
    """
    sim = IoTSimulator(seed=seed)
    events = sim.simulate_fleet(
        default_fleet_configs(),
        steps=steps,
        interval_minutes=interval_minutes,
    )
    valid_records, _rejected = parse_telemetry_records(events)
    fleet_spoilage = compute_fleet_spoilage(valid_records)
    pricing_rows = load_commodity_pricing()

    tonnage_map = {cfg.container_id: cfg.tonnage_mt for cfg in default_fleet_configs()}
    decisions = build_fleet_arbitrage_report(
        fleet_spoilage=fleet_spoilage,
        pricing_rows=pricing_rows,
        tonnage_map=tonnage_map,
    )

    spoilage_by_cid = {row["container_id"]: row for row in fleet_spoilage}
    merged_rows: List[Dict[str, Any]] = []
    for dec in decisions:
        sp = spoilage_by_cid.get(dec.container_id, {})
        base_hours = SPOILAGE_PARAMS.get(dec.commodity, {}).get("base_shelf_life_hours", 120.0)
        shelf_life_pct = round(
            min(100.0, max(0.0, (dec.remaining_shelf_life_hours / base_hours) * 100.0)),
            1,
        )
        row_dict = asdict(dec)
        row_dict.update(
            {
                "risk_level": sp.get("risk_level", "LOW"),
                "temperature_c": sp.get("temperature_c"),
                "humidity_pct": sp.get("humidity_pct"),
                "degradation_multiplier": sp.get("degradation_multiplier"),
                "base_shelf_life_hours": base_hours,
                "shelf_life_pct": shelf_life_pct,
            }
        )
        merged_rows.append(row_dict)

    at_risk_rows = [
        r
        for r in merged_rows
        if r["risk_level"] in ("MEDIUM", "HIGH", "CRITICAL") or r["reroute_recommended"]
    ]
    reroute_count = sum(1 for r in merged_rows if r["reroute_recommended"])
    total_gain = round(
        sum(r["spoilage_arbitrage_gain_usd"] for r in merged_rows if r["reroute_recommended"]),
        2,
    )
    remaining_values = [r["remaining_shelf_life_hours"] for r in merged_rows]
    avg_remaining = round(sum(remaining_values) / len(remaining_values), 1) if remaining_values else 0.0
    min_remaining = round(min(remaining_values), 1) if remaining_values else 0.0

    kpis = {
        "total_containers": len(merged_rows),
        "at_risk_containers": len(at_risk_rows),
        "reroute_recommended_count": reroute_count,
        "total_arbitrage_gain_usd": total_gain,
        "avg_remaining_shelf_life_hours": avg_remaining,
        "min_remaining_shelf_life_hours": min_remaining,
    }

    return {
        "kpis": kpis,
        "at_risk_rows": at_risk_rows,
        "all_decisions": merged_rows,
    }


def render_spoilage_arbitrage_tab(st: Any, px: Any, pd: Any) -> None:
    """Renders the Week 3 Spoilage Arbitrage & Reroute Decisions tab in Streamlit."""
    st.subheader("🔴 Spoilage Arbitrage & Reroute Optimizer")
    st.caption(
        "Evaluates Q10 thermal degradation and residual shelf life to recommend "
        "profitable secondary-market diversions before cargo spoils en route."
    )

    col_ctrl1, col_ctrl2 = st.columns(2)
    steps = col_ctrl1.slider(
        "Telemetry Steps per Container", 8, 48, 24, 4, key="arbitrage_steps"
    )
    seed = col_ctrl2.number_input(
        "Simulation Seed", min_value=1, max_value=99999, value=2026, key="arbitrage_seed"
    )

    bundle = prepare_spoilage_arbitrage_dashboard_data(steps=int(steps), seed=int(seed))
    kpis = bundle["kpis"]
    decisions_df = pd.DataFrame(bundle["all_decisions"])
    at_risk_df = pd.DataFrame(bundle["at_risk_rows"])

    m = st.columns(5)
    m[0].metric("Evaluated Containers", kpis["total_containers"])
    m[1].metric("At-Risk Containers", kpis["at_risk_containers"])
    m[2].metric("Reroutes Recommended", kpis["reroute_recommended_count"])
    m[3].metric("Total Arbitrage Gain", f"${kpis['total_arbitrage_gain_usd']:,.2f}")
    m[4].metric("Min Shelf-Life Left", f"{kpis['min_remaining_shelf_life_hours']:.1f} h")

    st.markdown("### At-Risk Containers & Recommended Secondary Markets")
    if not at_risk_df.empty:
        display_cols = [
            "container_id",
            "commodity",
            "risk_level",
            "remaining_shelf_life_hours",
            "best_secondary_market",
            "secondary_distance_km",
            "secondary_haulage_cost_usd",
            "spoilage_arbitrage_gain_usd",
            "reroute_recommended",
        ]
        st.dataframe(at_risk_df[display_cols], width="stretch")
    else:
        st.success("No at-risk containers detected under current simulation parameters.")

    if not decisions_df.empty:
        col_c1, col_c2 = st.columns(2)
        with col_c1:
            fig_gain = px.bar(
                decisions_df,
                x="container_id",
                y="spoilage_arbitrage_gain_usd",
                color="reroute_recommended",
                hover_data=["commodity", "best_secondary_market", "secondary_haulage_cost_usd"],
                title="Net Spoilage Arbitrage Gain (USD) by Container",
            )
            st.plotly_chart(fig_gain, width="stretch")

        with col_c2:
            fig_shelf = px.bar(
                decisions_df,
                x="shelf_life_pct",
                y="container_id",
                orientation="h",
                color="risk_level",
                hover_data=["remaining_shelf_life_hours", "base_shelf_life_hours"],
                title="Remaining Shelf-Life Countdown (%)",
            )
            st.plotly_chart(fig_shelf, width="stretch")

        st.markdown("### Actionable Reroute Directives")
        for row in bundle["all_decisions"]:
            if row["reroute_recommended"]:
                st.warning(
                    f"**{row['container_id']} ({row['commodity']})** → "
                    f"Divert to **{row['best_secondary_market']}** | {row['recommendation_reason']}"
                )
