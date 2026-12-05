"""
AtmoSync: Micro-Climate Arbitrage Analytics
Script: scripts/run_pipeline.py
Description: Week 4 Day 3 — Orchestrated telemetry, Kafka stream, Q10 spoilage,
             arbitrage decision, and alert dispatch runner with healthcheck.
"""

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.alert_dispatcher import AlertDispatcher
from src.iot_simulator import IoTSimulator, default_fleet_configs
from src.kafka_stream import (
    DEFAULT_TELEMETRY_TOPIC,
    InMemoryKafkaBroker,
    KafkaStreamMonitor,
    TelemetryConsumer,
    TelemetryProducer,
    run_consumer_lag_benchmark,
)
from src.reroute_optimizer import build_fleet_arbitrage_report
from src.spoilage_engine import compute_fleet_spoilage
from src.warehouse_loader import load_commodity_pricing


REQUIRED_PIPELINE_FILES: List[str] = [
    "data/commodity_pricing.csv",
    "data/commodity_storage_profiles.csv",
    "sql/snowflake_schema.sql",
    "sql/snowflake_optimization.sql",
    "dbt/dbt_project.yml",
    "dbt/models/staging/stg_telemetry_enriched.sql",
    "dbt/models/marts/fct_spoilage_arbitrage.sql",
    "dbt/models/marts/fct_spoilage_arbitrage_materialized.sql",
]


def run_healthcheck(repo_root: Optional[Path] = None) -> Dict[str, Any]:
    """
    Verifies required data/SQL/dbt artifacts exist and runs a fast streaming
    consumer-lag SLA check.
    """
    root = repo_root or REPO_ROOT
    missing_files = [
        rel for rel in REQUIRED_PIPELINE_FILES if not (root / rel).exists()
    ]
    pricing_rows = load_commodity_pricing(
        str(root / "data" / "commodity_pricing.csv")
    )
    lag_report = run_consumer_lag_benchmark(
        steps_per_container=10,
        num_partitions=4,
        group_ids=("atmosync-staging-ingest", "atmosync-spoilage-scorer"),
        batch_size=50,
        lag_threshold=0,
        seed=2026,
    )

    healthy = (
        len(missing_files) == 0
        and len(pricing_rows) > 0
        and bool(lag_report["all_groups_within_sla"])
    )
    return {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "healthy": healthy,
        "missing_files": missing_files,
        "pricing_rows_loaded": len(pricing_rows),
        "stream_all_groups_within_sla": lag_report["all_groups_within_sla"],
        "stream_max_final_lag": lag_report["max_final_lag"],
    }


def run_scheduled_pipeline(
    steps_per_container: int = 24,
    seed: int = 2026,
    dry_run_alerts: bool = True,
    output_dir: Optional[str] = None,
    repo_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Executes the full AtmoSync batch/stream orchestration cycle:
      1. Simulate fleet IoT events
      2. Stream & validate via Kafka-style broker + lag check
      3. Compute Q10 spoilage kinetics
      4. Compute reroute arbitrage decisions
      5. Evaluate & dispatch alerts (dry-run by default)
    """
    if steps_per_container <= 0:
        raise ValueError("steps_per_container must be > 0.")

    root = repo_root or REPO_ROOT
    t_start = time.perf_counter()

    # 1. Simulate fleet telemetry
    configs = default_fleet_configs()
    events = IoTSimulator(seed=seed).simulate_fleet(
        configs, steps=steps_per_container, interval_minutes=15
    )

    # 2. Stream ingest + lag verification
    broker = InMemoryKafkaBroker(num_partitions=4)
    TelemetryProducer(broker, topic=DEFAULT_TELEMETRY_TOPIC).send_batch(events)
    consumer = TelemetryConsumer(
        broker, topic=DEFAULT_TELEMETRY_TOPIC, group_id="atmosync-scheduler"
    )
    valid_records, dlq_items = consumer.consume_batch(max_records=len(events) + 10)
    lag_status = KafkaStreamMonitor(
        broker, topic=DEFAULT_TELEMETRY_TOPIC, lag_threshold=0
    ).inspect_groups(["atmosync-scheduler"])

    # 3. Spoilage kinetics
    fleet_spoilage = compute_fleet_spoilage(valid_records)

    # 4. Reroute arbitrage
    pricing_rows = load_commodity_pricing(
        str(root / "data" / "commodity_pricing.csv")
    )
    tonnage_map = {cfg.container_id: cfg.tonnage_mt for cfg in configs}
    decisions = build_fleet_arbitrage_report(
        fleet_spoilage=fleet_spoilage,
        pricing_rows=pricing_rows,
        tonnage_map=tonnage_map,
    )

    # 5. Alert dispatch
    alert_summary = AlertDispatcher().dispatch(decisions, dry_run=dry_run_alerts)

    elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
    total_gain = round(
        sum(
            d.spoilage_arbitrage_gain_usd
            for d in decisions
            if d.reroute_recommended
        ),
        2,
    )

    summary: Dict[str, Any] = {
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "OK" if lag_status["healthy"] else "DEGRADED",
        "elapsed_ms": elapsed_ms,
        "events_simulated": len(events),
        "valid_records": len(valid_records),
        "dlq_count": len(dlq_items),
        "stream_healthy": lag_status["healthy"],
        "containers_scored": len(fleet_spoilage),
        "reroutes_recommended": sum(
            1 for d in decisions if d.reroute_recommended
        ),
        "total_arbitrage_gain_usd": total_gain,
        "alerts_triggered": alert_summary["triggered_count"],
        "alerts_dispatched": alert_summary["dispatched_count"],
        "dry_run_alerts": dry_run_alerts,
    }

    if output_dir:
        out_path = Path(output_dir)
        out_path.mkdir(parents=True, exist_ok=True)
        run_file = out_path / "pipeline_run_summary.json"
        run_file.write_text(json.dumps(summary, indent=2), encoding="utf-8")
        summary["summary_file"] = str(run_file)

    return summary


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="AtmoSync scheduled pipeline runner and healthcheck."
    )
    parser.add_argument(
        "--healthcheck",
        action="store_true",
        help="Run pipeline artifact & stream lag healthcheck only.",
    )
    parser.add_argument("--steps", type=int, default=24)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--output-dir", type=str, default=None)
    args = parser.parse_args(argv)

    if args.healthcheck:
        res = run_healthcheck()
        print(json.dumps(res, indent=2))
        return 0 if res["healthy"] else 1

    res = run_scheduled_pipeline(
        steps_per_container=args.steps,
        seed=args.seed,
        output_dir=args.output_dir,
    )
    print(json.dumps(res, indent=2))
    return 0 if res["status"] == "OK" else 1


if __name__ == "__main__":
    raise SystemExit(main())
