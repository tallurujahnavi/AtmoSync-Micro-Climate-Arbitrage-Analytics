"""
AtmoSync: Micro-Climate Arbitrage Analytics
Script: scripts/evaluate_arbitrage_model.py
Description: Week 4 Day 5 — Evaluates Q10 spoilage kinetics, reroute arbitrage
             net financial recovery, and Kafka stream throughput across seeds,
             and writes `reports/model_evaluation_summary.md`.
"""

from datetime import datetime, timezone
from pathlib import Path
import statistics
import sys
from typing import Any, Dict, List, Optional, Sequence

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.climate_telemetry import COMMODITY_STORAGE_PROFILES, parse_telemetry_records
from src.iot_simulator import IoTSimulator, default_fleet_configs
from src.kafka_stream import run_consumer_lag_benchmark
from src.reroute_optimizer import build_fleet_arbitrage_report
from src.spoilage_engine import (
    SPOILAGE_PARAMS,
    compute_fleet_spoilage,
    compute_q10_degradation_multiplier,
)
from src.warehouse_loader import load_commodity_pricing


def evaluate_across_seeds(
    seeds: Sequence[int] = (101, 2026, 4096),
    steps: int = 24,
) -> Dict[str, Any]:
    """Runs end-to-end spoilage and arbitrage evaluation across multiple seeds."""
    pricing_rows = load_commodity_pricing(
        str(REPO_ROOT / "data" / "commodity_pricing.csv")
    )
    configs = default_fleet_configs()
    tonnage_map = {c.container_id: c.tonnage_mt for c in configs}

    seed_runs: List[Dict[str, Any]] = []
    for seed in seeds:
        events = IoTSimulator(seed=seed).simulate_fleet(
            configs, steps=steps, interval_minutes=15
        )
        valid_records, rejected = parse_telemetry_records(events)
        fleet_spoilage = compute_fleet_spoilage(valid_records)
        decisions = build_fleet_arbitrage_report(
            fleet_spoilage=fleet_spoilage,
            pricing_rows=pricing_rows,
            tonnage_map=tonnage_map,
        )
        reroutes = [d for d in decisions if d.reroute_recommended]
        total_gain = round(sum(d.spoilage_arbitrage_gain_usd for d in reroutes), 2)
        avg_remaining = round(
            statistics.mean(d.remaining_shelf_life_hours for d in decisions), 2
        )
        seed_runs.append(
            {
                "seed": seed,
                "events": len(events),
                "rejected": len(rejected),
                "containers": len(decisions),
                "reroutes_recommended": len(reroutes),
                "total_arbitrage_gain_usd": total_gain,
                "avg_remaining_shelf_life_hours": avg_remaining,
            }
        )

    stream_bench = run_consumer_lag_benchmark(
        steps_per_container=steps,
        num_partitions=4,
        batch_size=50,
        lag_threshold=0,
        seed=seeds[0],
    )

    commodity_sensitivity: List[Dict[str, Any]] = []
    for commodity, prof in sorted(COMMODITY_STORAGE_PROFILES.items()):
        t_ideal = (prof["temp_min_c"] + prof["temp_max_c"]) / 2.0
        rh_ideal = (prof["hum_min_pct"] + prof["hum_max_pct"]) / 2.0
        plus_5c = compute_q10_degradation_multiplier(
            commodity, t_ideal + 5.0, rh_ideal
        )
        plus_10c = compute_q10_degradation_multiplier(
            commodity, t_ideal + 10.0, rh_ideal
        )
        commodity_sensitivity.append(
            {
                "commodity": commodity,
                "q10": SPOILAGE_PARAMS[commodity]["q10"],
                "base_shelf_life_hours": SPOILAGE_PARAMS[commodity][
                    "base_shelf_life_hours"
                ],
                "remaining_at_plus_5c_hours": plus_5c.remaining_shelf_life_hours,
                "remaining_at_plus_10c_hours": plus_10c.remaining_shelf_life_hours,
            }
        )

    return {
        "evaluated_at_utc": datetime.now(timezone.utc).isoformat(),
        "seed_runs": seed_runs,
        "stream_benchmark": stream_bench,
        "commodity_sensitivity": commodity_sensitivity,
    }


def render_evaluation_markdown(results: Dict[str, Any]) -> str:
    """Formats evaluation results into a Markdown report."""
    lines = [
        "# AtmoSync — Model & Spoilage Arbitrage Evaluation Summary",
        "",
        f"> **Generated (UTC):** `{results['evaluated_at_utc']}`  ",
        "> **Scope:** $Q_{10}$ Thermal Spoilage Kinetics, Reroute Arbitrage Financial Model, and Partitioned Stream Throughput",
        "",
        "## 1. Multi-Seed Fleet Arbitrage Evaluation",
        "",
        "| Seed | Events | Rejected | Containers | Reroutes Recommended | Total Arbitrage Gain (USD) | Avg Remaining Shelf-Life (h) |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results["seed_runs"]:
        lines.append(
            f"| {r['seed']} | {r['events']} | {r['rejected']} | {r['containers']} | "
            f"{r['reroutes_recommended']} | ${r['total_arbitrage_gain_usd']:,.2f} | "
            f"{r['avg_remaining_shelf_life_hours']:.2f} |"
        )

    sb = results["stream_benchmark"]
    lines.extend(
        [
            "",
            "## 2. Streaming Throughput & Consumer Lag SLA",
            "",
            f"- **Events Published:** `{sb['events_published']}` across `{sb['num_partitions']}` partitions",
            f"- **Max Final Consumer Lag:** `{sb['max_final_lag']}` (SLA threshold: `{sb['lag_threshold']}`)",
            f"- **All Consumer Groups Within SLA:** `{sb['all_groups_within_sla']}`",
            f"- **Measured Throughput:** `{sb['throughput_events_per_sec']}` events/sec (`{sb['elapsed_ms']}` ms)",
            "",
            "## 3. Commodity $Q_{10}$ Thermal Sensitivity",
            "",
            "| Commodity | $Q_{10}$ Factor | Base Shelf-Life (h) | +5 °C Excursion (h) | +10 °C Excursion (h) |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for c in results["commodity_sensitivity"]:
        lines.append(
            f"| {c['commodity']} | {c['q10']:.2f} | {c['base_shelf_life_hours']:.1f} | "
            f"{c['remaining_at_plus_5c_hours']:.1f} | {c['remaining_at_plus_10c_hours']:.1f} |"
        )

    lines.append("")
    return "\n".join(lines)


def write_evaluation_report(output_path: Optional[Path] = None) -> Path:
    results = evaluate_across_seeds()
    md = render_evaluation_markdown(results)
    target = output_path or (REPO_ROOT / "reports" / "model_evaluation_summary.md")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(md, encoding="utf-8")
    return target


if __name__ == "__main__":
    written = write_evaluation_report()
    print(f"Wrote evaluation summary to {written}")
