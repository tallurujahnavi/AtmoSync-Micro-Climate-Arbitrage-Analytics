"""
AtmoSync: Micro-Climate Arbitrage Analytics
Module: reroute_optimizer.py
Description: Week 3 Day 2 — Spoilage Arbitrage financial model computing
             secondary-market net value, haulage cost, breakeven distance,
             and optimal reroute decisions for at-risk refrigerated cargo.
"""

import math
from dataclasses import dataclass
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Tuple

try:
    from src.spoilage_engine import (
        SPOILAGE_PARAMS,
        SpoilageResult,
        assess_spoilage_risk,
        compute_q10_degradation_multiplier,
    )
    from src.climate_telemetry import COMMODITY_STORAGE_PROFILES
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from spoilage_engine import (
        SPOILAGE_PARAMS,
        SpoilageResult,
        assess_spoilage_risk,
        compute_q10_degradation_multiplier,
    )
    from climate_telemetry import COMMODITY_STORAGE_PROFILES


# Primary market salvage value fraction when cargo arrives fully spoiled
PRIMARY_SALVAGE_FLOOR_PCT: float = 0.05  # 5 % of cargo value

# Default secondary market price factor when commodity_pricing not available
DEFAULT_SECONDARY_PRICE_FACTOR: float = 0.87


@dataclass(frozen=True)
class RerouteScenario:
    """Defines a candidate secondary market diversion for spoilage arbitrage."""
    market_name: str
    distance_km: float
    eta_hours: float
    secondary_price_factor: float
    haulage_cost_usd_per_mt_km: float


@dataclass(frozen=True)
class ArbitrageDecision:
    """Full spoilage arbitrage financial evaluation output."""
    container_id: str
    commodity: str
    tonnage_mt: float
    spot_price_usd_per_mt: float
    remaining_shelf_life_hours: float
    primary_market: str
    primary_eta_hours: float
    primary_net_value_usd: float        # Salvage floor if spoiled en route
    best_secondary_market: str
    secondary_distance_km: float
    secondary_eta_hours: float
    secondary_haulage_cost_usd: float
    secondary_cargo_value_usd: float
    net_secondary_value_usd: float
    spoilage_arbitrage_gain_usd: float  # Net secondary - primary salvage floor
    reroute_recommended: bool
    recommendation_reason: str


def compute_haulage_cost(
    distance_km: float,
    tonnage_mt: float,
    haulage_cost_usd_per_mt_km: float,
) -> float:
    """Total road/sea haulage cost for a cargo diversion."""
    if distance_km < 0 or tonnage_mt <= 0 or haulage_cost_usd_per_mt_km <= 0:
        raise ValueError("distance_km must be >= 0, tonnage_mt and haulage_cost must be > 0.")
    return round(distance_km * tonnage_mt * haulage_cost_usd_per_mt_km, 2)


def compute_breakeven_diversion_distance(
    spot_price_usd_per_mt: float,
    secondary_price_factor: float,
    haulage_cost_usd_per_mt_km: float,
    tonnage_mt: float,
    primary_salvage_floor_pct: float = PRIMARY_SALVAGE_FLOOR_PCT,
) -> float:
    """
    Returns the maximum secondary-market diversion distance (km) beyond which
    haulage costs exceed the arbitrage gain over the primary salvage floor.

        breakeven_km = (secondary_net_per_mt - salvage_per_mt) / (haulage_per_mt_km * tonnage)
                       × tonnage
                     = (factor - salvage_pct) × spot / haulage_per_mt_km
    """
    if spot_price_usd_per_mt <= 0 or tonnage_mt <= 0 or haulage_cost_usd_per_mt_km <= 0:
        raise ValueError("All financial parameters must be positive.")
    salvage_per_mt = spot_price_usd_per_mt * primary_salvage_floor_pct
    secondary_per_mt = spot_price_usd_per_mt * secondary_price_factor
    gain_per_mt = secondary_per_mt - salvage_per_mt
    if gain_per_mt <= 0:
        return 0.0
    return round(gain_per_mt / haulage_cost_usd_per_mt_km, 1)


def evaluate_reroute(
    container_id: str,
    commodity: str,
    tonnage_mt: float,
    spot_price_usd_per_mt: float,
    primary_market: str,
    primary_eta_hours: float,
    spoilage_result: SpoilageResult,
    candidate_markets: List[RerouteScenario],
) -> ArbitrageDecision:
    """
    Evaluates all candidate secondary markets and selects the one that maximises
    Net Secondary Value over the primary salvage floor.

    Net Secondary Value = (V_cargo × P_secondary_factor) - (Distance × Tonnage × C_haulage)
    Spoilage Arbitrage Gain = Net Secondary Value - Primary Salvage Floor

    Returns an ArbitrageDecision with reroute_recommended=True when the best
    candidate (a) can be reached before spoilage and (b) yields positive gain.
    """
    if tonnage_mt <= 0:
        raise ValueError("tonnage_mt must be > 0.")
    if spot_price_usd_per_mt <= 0:
        raise ValueError("spot_price_usd_per_mt must be > 0.")
    if not candidate_markets:
        raise ValueError("At least one candidate_markets entry is required.")

    primary_cargo_value = spot_price_usd_per_mt * tonnage_mt
    primary_salvage = round(primary_cargo_value * PRIMARY_SALVAGE_FLOOR_PCT, 2)

    remaining = spoilage_result.remaining_shelf_life_hours
    best_scenario: Optional[RerouteScenario] = None
    best_net_value: float = -math.inf

    for scenario in candidate_markets:
        if scenario.eta_hours >= remaining:
            continue            # Cannot reach in time — skip
        cargo_value = primary_cargo_value * scenario.secondary_price_factor
        haulage = compute_haulage_cost(
            scenario.distance_km, tonnage_mt, scenario.haulage_cost_usd_per_mt_km
        )
        net_value = round(cargo_value - haulage, 2)
        if net_value > best_net_value:
            best_net_value = net_value
            best_scenario = scenario

    if best_scenario is None:
        # All candidates unreachable before spoilage or no feasible diversion
        fallback = min(candidate_markets, key=lambda s: s.eta_hours)
        cargo_value = round(primary_cargo_value * fallback.secondary_price_factor, 2)
        haulage = compute_haulage_cost(
            fallback.distance_km, tonnage_mt, fallback.haulage_cost_usd_per_mt_km
        )
        return ArbitrageDecision(
            container_id=container_id,
            commodity=commodity,
            tonnage_mt=tonnage_mt,
            spot_price_usd_per_mt=spot_price_usd_per_mt,
            remaining_shelf_life_hours=remaining,
            primary_market=primary_market,
            primary_eta_hours=primary_eta_hours,
            primary_net_value_usd=primary_salvage,
            best_secondary_market=fallback.market_name,
            secondary_distance_km=fallback.distance_km,
            secondary_eta_hours=fallback.eta_hours,
            secondary_haulage_cost_usd=haulage,
            secondary_cargo_value_usd=cargo_value,
            net_secondary_value_usd=round(cargo_value - haulage, 2),
            spoilage_arbitrage_gain_usd=round(cargo_value - haulage - primary_salvage, 2),
            reroute_recommended=False,
            recommendation_reason="No reachable secondary market before spoilage.",
        )

    cargo_value_best = round(primary_cargo_value * best_scenario.secondary_price_factor, 2)
    haulage_best = compute_haulage_cost(
        best_scenario.distance_km, tonnage_mt, best_scenario.haulage_cost_usd_per_mt_km
    )
    net_best = round(cargo_value_best - haulage_best, 2)
    gain = round(net_best - primary_salvage, 2)
    reroute = gain > 0

    if reroute:
        reason = (
            f"Divert to {best_scenario.market_name} (+${gain:,.2f} gain over salvage). "
            f"Remaining shelf-life {remaining:.1f} h > ETA {best_scenario.eta_hours:.1f} h."
        )
    else:
        reason = "Secondary market gain does not exceed primary salvage floor."

    return ArbitrageDecision(
        container_id=container_id,
        commodity=commodity,
        tonnage_mt=tonnage_mt,
        spot_price_usd_per_mt=spot_price_usd_per_mt,
        remaining_shelf_life_hours=remaining,
        primary_market=primary_market,
        primary_eta_hours=primary_eta_hours,
        primary_net_value_usd=primary_salvage,
        best_secondary_market=best_scenario.market_name,
        secondary_distance_km=best_scenario.distance_km,
        secondary_eta_hours=best_scenario.eta_hours,
        secondary_haulage_cost_usd=haulage_best,
        secondary_cargo_value_usd=cargo_value_best,
        net_secondary_value_usd=net_best,
        spoilage_arbitrage_gain_usd=gain,
        reroute_recommended=reroute,
        recommendation_reason=reason,
    )


def build_fleet_arbitrage_report(
    fleet_spoilage: List[Dict[str, Any]],
    pricing_rows: List[Dict[str, Any]],
    tonnage_map: Optional[Dict[str, float]] = None,
) -> List[ArbitrageDecision]:
    """
    Builds spoilage arbitrage decisions for every container using fleet
    spoilage output from `spoilage_engine.compute_fleet_spoilage` and pricing
    rows from `warehouse_loader.load_commodity_pricing`.

    Returns a list of ArbitrageDecision sorted by descending arbitrage gain.
    """
    # Index pricing rows by commodity and tier
    primary_pricing: Dict[str, Dict[str, Any]] = {}
    secondary_markets: Dict[str, List[RerouteScenario]] = {}
    for row in pricing_rows:
        commodity = row["commodity"]
        if row["market_tier"] == "PRIMARY":
            primary_pricing[commodity] = row
        else:
            # Approximate ETA: 100 km / (avg 60 km/h road) = 1.67 h per 100 km
            dist_km = 250.0  # default secondary radius
            eta = round(dist_km / 60.0, 1)
            secondary_markets.setdefault(commodity, []).append(
                RerouteScenario(
                    market_name=row["market_name"],
                    distance_km=dist_km,
                    eta_hours=eta,
                    secondary_price_factor=row["secondary_price_factor"],
                    haulage_cost_usd_per_mt_km=row["haulage_cost_usd_per_mt_km"],
                )
            )

    decisions: List[ArbitrageDecision] = []
    for row in fleet_spoilage:
        cid = row["container_id"]
        commodity = row["commodity"]
        if commodity not in primary_pricing or commodity not in secondary_markets:
            continue
        pp = primary_pricing[commodity]
        spoilage_result = compute_q10_degradation_multiplier(
            commodity, row["temperature_c"], row["humidity_pct"]
        )
        decision = evaluate_reroute(
            container_id=cid,
            commodity=commodity,
            tonnage_mt=(tonnage_map or {}).get(cid, 20.0),
            spot_price_usd_per_mt=pp["spot_price_usd_per_mt"],
            primary_market=pp["market_name"],
            primary_eta_hours=row.get("primary_eta_hours", 24.0),
            spoilage_result=spoilage_result,
            candidate_markets=secondary_markets[commodity],
        )
        decisions.append(decision)

    decisions.sort(key=lambda d: d.spoilage_arbitrage_gain_usd, reverse=True)
    return decisions
