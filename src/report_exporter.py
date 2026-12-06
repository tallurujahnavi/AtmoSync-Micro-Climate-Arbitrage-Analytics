"""
AtmoSync: Micro-Climate Arbitrage Analytics
Module: report_exporter.py
Description: Week 4 Day 4 — Cold-chain compliance audit report builder and
             CSV/JSON exporter for regulatory and operational sign-off.
"""

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence

try:
    from src.climate_telemetry import (
        TelemetryRecord,
        parse_telemetry_records,
        summarize_by_container,
    )
    from src.iot_simulator import IoTSimulator, default_fleet_configs
    from src.reroute_optimizer import ArbitrageDecision, build_fleet_arbitrage_report
    from src.spoilage_engine import compute_fleet_spoilage
    from src.warehouse_loader import load_commodity_pricing
except ImportError:
    SRC_DIR = Path(__file__).resolve().parent
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from climate_telemetry import (
        TelemetryRecord,
        parse_telemetry_records,
        summarize_by_container,
    )
    from iot_simulator import IoTSimulator, default_fleet_configs
    from reroute_optimizer import ArbitrageDecision, build_fleet_arbitrage_report
    from spoilage_engine import compute_fleet_spoilage
    from warehouse_loader import load_commodity_pricing


AUDIT_CSV_COLUMNS: List[str] = [
    "container_id",
    "commodity",
    "total_readings",
    "temp_excursions",
    "humidity_excursions",
    "compliance_pct",
    "avg_temp_c",
    "avg_humidity_pct",
    "remaining_shelf_life_hours",
    "best_secondary_market",
    "spoilage_arbitrage_gain_usd",
    "reroute_recommended",
    "audit_status",
]


def build_compliance_audit_records(
    records: Sequence[TelemetryRecord],
    decisions: Sequence[ArbitrageDecision],
) -> List[Dict[str, Any]]:
    """
    Combines container telemetry compliance metrics with spoilage arbitrage
    decisions into standardized audit records.
    """
    summaries = summarize_by_container(list(records))
    decision_by_cid = {dec.container_id: dec for dec in decisions}

    audit_rows: List[Dict[str, Any]] = []
    for cid in sorted(set(summaries) | set(decision_by_cid)):
        s = summaries.get(cid, {})
        comp = s.get("commodity_compliance", {})
        d = decision_by_cid.get(cid)

        total = int(s.get("record_count", 0))
        temp_exc = int(comp.get("temp_excursions", 0))
        hum_exc = int(comp.get("humidity_excursions", 0))
        out_of_band_pct = float(comp.get("out_of_band_pct", 0.0))
        compliance_pct = round(max(0.0, 100.0 - out_of_band_pct), 2)

        if compliance_pct >= 95.0 and not (d and d.reroute_recommended):
            audit_status = "COMPLIANT"
        elif d and d.reroute_recommended:
            audit_status = "REROUTE_ACTION_REQUIRED"
        else:
            audit_status = "EXCURSION_FLAGGED"

        audit_rows.append(
            {
                "container_id": cid,
                "commodity": comp.get("commodity") or (d.commodity if d else "UNKNOWN"),
                "total_readings": total,
                "temp_excursions": temp_exc,
                "humidity_excursions": hum_exc,
                "compliance_pct": compliance_pct,
                "avg_temp_c": s.get("temperature_c", {}).get("avg", 0.0),
                "avg_humidity_pct": s.get("humidity_pct", {}).get("avg", 0.0),
                "remaining_shelf_life_hours": d.remaining_shelf_life_hours if d else 0.0,
                "best_secondary_market": d.best_secondary_market if d else "",
                "spoilage_arbitrage_gain_usd": d.spoilage_arbitrage_gain_usd if d else 0.0,
                "reroute_recommended": bool(d.reroute_recommended) if d else False,
                "audit_status": audit_status,
            }
        )

    return audit_rows


def export_audit_csv(audit_rows: Sequence[Dict[str, Any]], output_path: str) -> Path:
    """Exports compliance audit rows to a CSV file."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=AUDIT_CSV_COLUMNS)
        writer.writeheader()
        for row in audit_rows:
            writer.writerow({col: row.get(col, "") for col in AUDIT_CSV_COLUMNS})
    return path


def export_audit_json(
    audit_rows: Sequence[Dict[str, Any]],
    output_path: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> Path:
    """Exports compliance audit rows and summary totals as structured JSON."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    total_gain = round(
        sum(
            float(r["spoilage_arbitrage_gain_usd"])
            for r in audit_rows
            if r.get("reroute_recommended")
        ),
        2,
    )
    payload = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "container_count": len(audit_rows),
        "reroute_action_count": sum(
            1 for r in audit_rows if r.get("reroute_recommended")
        ),
        "total_recommended_arbitrage_gain_usd": total_gain,
        "metadata": metadata or {},
        "records": list(audit_rows),
    }
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def generate_compliance_audit_bundle(
    output_dir: str,
    steps: int = 24,
    seed: int = 2026,
) -> Dict[str, Any]:
    """Runs end-to-end simulation and exports both CSV and JSON audit files."""
    if steps <= 0:
        raise ValueError("steps must be > 0.")

    configs = default_fleet_configs()
    events = IoTSimulator(seed=seed).simulate_fleet(
        configs, steps=steps, interval_minutes=15
    )
    valid_records, _ = parse_telemetry_records(events)
    fleet_spoilage = compute_fleet_spoilage(valid_records)
    pricing_rows = load_commodity_pricing()
    tonnage_map = {c.container_id: c.tonnage_mt for c in configs}
    decisions = build_fleet_arbitrage_report(
        fleet_spoilage=fleet_spoilage,
        pricing_rows=pricing_rows,
        tonnage_map=tonnage_map,
    )

    audit_rows = build_compliance_audit_records(valid_records, decisions)
    out = Path(output_dir)
    csv_path = export_audit_csv(audit_rows, str(out / "compliance_audit.csv"))
    json_path = export_audit_json(
        audit_rows,
        str(out / "compliance_audit.json"),
        metadata={"steps": steps, "seed": seed},
    )
    return {
        "csv_path": str(csv_path),
        "json_path": str(json_path),
        "record_count": len(audit_rows),
    }
