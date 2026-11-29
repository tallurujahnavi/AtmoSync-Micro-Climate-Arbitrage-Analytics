"""
AtmoSync: Micro-Climate Arbitrage Analytics
Module: spoilage_engine.py
Description: Week 3 Day 1 — Arrhenius / Q10 thermal respiration spoilage
             kinetics engine computing degradation multipliers, remaining
             shelf-life, and spoilage risk levels for refrigerated cargo.
"""

import math
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Dict, List, Optional

try:
    from src.climate_telemetry import COMMODITY_STORAGE_PROFILES, TelemetryRecord
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from climate_telemetry import COMMODITY_STORAGE_PROFILES, TelemetryRecord


# Q10 spoilage kinetics parameters keyed to commodity
# Fields: q10 (dimensionless), humidity_alpha, base_shelf_life_hours, ideal_temp_c
SPOILAGE_PARAMS: Dict[str, Dict[str, float]] = {
    "Avocado":    {"q10": 2.20, "humidity_alpha": 0.45, "base_shelf_life_hours": 168.0, "ideal_temp_c": 6.0},
    "Banana":     {"q10": 2.00, "humidity_alpha": 0.35, "base_shelf_life_hours": 240.0, "ideal_temp_c": 13.75},
    "Mango":      {"q10": 2.10, "humidity_alpha": 0.40, "base_shelf_life_hours": 192.0, "ideal_temp_c": 11.5},
    "Strawberry": {"q10": 2.50, "humidity_alpha": 0.55, "base_shelf_life_hours":  96.0, "ideal_temp_c": 1.0},
    "Tomato":     {"q10": 2.15, "humidity_alpha": 0.40, "base_shelf_life_hours": 144.0, "ideal_temp_c": 11.75},
}

# Thresholds for shelf-life remaining vs. transit time ratio
RISK_THRESHOLDS = {"CRITICAL": 0.5, "WARNING": 0.75}


@dataclass(frozen=True)
class SpoilageResult:
    """Output of a single Q10 degradation computation."""
    commodity: str
    actual_temp_c: float
    actual_hum_pct: float
    ideal_temp_c: float
    delta_temp_c: float
    q10_factor: float
    humidity_multiplier: float
    degradation_multiplier: float
    base_shelf_life_hours: float
    remaining_shelf_life_hours: float
    degradation_pct: float


def compute_q10_degradation_multiplier(
    commodity: str,
    actual_temp_c: float,
    actual_hum_pct: float,
    ideal_hum_pct: Optional[float] = None,
) -> SpoilageResult:
    """
    Computes Arrhenius/Q10 thermal respiration degradation multiplier:

        M = Q10^(ΔT/10) × (1 + |Hum - Hum_ideal| / 100 × α)

    Args:
        commodity: One of the five supported perishables.
        actual_temp_c: Measured container temperature (°C).
        actual_hum_pct: Measured container relative humidity (%).
        ideal_hum_pct: Override ideal humidity; defaults to storage profile midpoint.

    Returns:
        SpoilageResult with all kinetics intermediates and remaining shelf-life.
    """
    if commodity not in SPOILAGE_PARAMS:
        raise ValueError(
            f"Unknown commodity '{commodity}'. Supported: {list(SPOILAGE_PARAMS.keys())}"
        )

    params = SPOILAGE_PARAMS[commodity]
    profile = COMMODITY_STORAGE_PROFILES[commodity]
    q10 = params["q10"]
    alpha = params["humidity_alpha"]
    base_shelf = params["base_shelf_life_hours"]
    ideal_temp = params["ideal_temp_c"]

    if ideal_hum_pct is None:
        ideal_hum_pct = (profile["hum_min_pct"] + profile["hum_max_pct"]) / 2.0

    delta_t = max(0.0, actual_temp_c - ideal_temp)
    q10_component = q10 ** (delta_t / 10.0)
    hum_component = 1.0 + (abs(actual_hum_pct - ideal_hum_pct) / 100.0) * alpha
    degradation = q10_component * hum_component
    remaining = base_shelf / degradation
    degradation_pct = round(min(100.0, (1.0 - remaining / base_shelf) * 100.0), 2)

    return SpoilageResult(
        commodity=commodity,
        actual_temp_c=round(actual_temp_c, 3),
        actual_hum_pct=round(actual_hum_pct, 3),
        ideal_temp_c=ideal_temp,
        delta_temp_c=round(delta_t, 3),
        q10_factor=q10,
        humidity_multiplier=round(hum_component, 4),
        degradation_multiplier=round(degradation, 4),
        base_shelf_life_hours=base_shelf,
        remaining_shelf_life_hours=round(remaining, 2),
        degradation_pct=degradation_pct,
    )


def assess_spoilage_risk(
    result: SpoilageResult,
    primary_eta_hours: float,
) -> str:
    """
    Returns 'CRITICAL', 'WARNING', or 'SAFE' based on remaining shelf-life
    relative to primary market ETA.
    """
    if primary_eta_hours <= 0:
        raise ValueError("primary_eta_hours must be > 0.")
    if result.remaining_shelf_life_hours <= 0:
        return "CRITICAL"
    ratio = result.remaining_shelf_life_hours / primary_eta_hours
    if ratio < RISK_THRESHOLDS["CRITICAL"]:
        return "CRITICAL"
    if ratio < RISK_THRESHOLDS["WARNING"]:
        return "WARNING"
    return "SAFE"


def compute_fleet_spoilage(
    records: List[TelemetryRecord],
    primary_eta_hours_map: Optional[Dict[str, float]] = None,
) -> List[Dict]:
    """
    Computes spoilage kinetics and risk levels for the latest telemetry event
    per container. Returns a list of dicts suitable for dashboard rendering.
    """
    latest: Dict[str, TelemetryRecord] = {}
    for rec in records:
        if rec.container_id not in latest or rec.timestamp > latest[rec.container_id].timestamp:
            latest[rec.container_id] = rec

    output = []
    for cid, rec in sorted(latest.items()):
        if not rec.commodity or rec.commodity not in SPOILAGE_PARAMS:
            continue
        try:
            result = compute_q10_degradation_multiplier(rec.commodity, rec.temperature_c, rec.humidity_pct)
            eta = (primary_eta_hours_map or {}).get(cid, 24.0)
            risk = assess_spoilage_risk(result, eta)
            output.append({
                "container_id": cid,
                "commodity": result.commodity,
                "temperature_c": result.actual_temp_c,
                "humidity_pct": result.actual_hum_pct,
                "delta_temp_c": result.delta_temp_c,
                "degradation_multiplier": result.degradation_multiplier,
                "remaining_shelf_life_hours": result.remaining_shelf_life_hours,
                "degradation_pct": result.degradation_pct,
                "primary_eta_hours": eta,
                "spoilage_risk": risk,
            })
        except ValueError:
            continue
    return output
