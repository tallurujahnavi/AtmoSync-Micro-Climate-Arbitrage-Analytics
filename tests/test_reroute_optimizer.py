"""
Unit tests for src/reroute_optimizer.py — Week 3 Day 2 Spoilage Arbitrage financial model.
"""

import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

from reroute_optimizer import (
    PRIMARY_SALVAGE_FLOOR_PCT,
    ArbitrageDecision,
    RerouteScenario,
    build_fleet_arbitrage_report,
    compute_breakeven_diversion_distance,
    compute_haulage_cost,
    evaluate_reroute,
)
from spoilage_engine import compute_fleet_spoilage, compute_q10_degradation_multiplier
from iot_simulator import IoTSimulator, default_fleet_configs
from climate_telemetry import parse_telemetry_records
from warehouse_loader import load_commodity_pricing


class TestRerouteOptimizer(unittest.TestCase):

    def _avocado_spoilage(self, temp_c: float = 12.0) -> object:
        return compute_q10_degradation_multiplier("Avocado", actual_temp_c=temp_c, actual_hum_pct=88.0)

    def _candidate_markets(self):
        return [
            RerouteScenario("Vellore Cold Hub", distance_km=120.0, eta_hours=2.0,
                            secondary_price_factor=0.865, haulage_cost_usd_per_mt_km=0.18),
            RerouteScenario("Hosur Agri Terminal", distance_km=180.0, eta_hours=3.0,
                            secondary_price_factor=0.837, haulage_cost_usd_per_mt_km=0.18),
        ]

    def test_haulage_cost_calculation(self):
        cost = compute_haulage_cost(120.0, 20.0, 0.18)
        self.assertAlmostEqual(cost, 432.0, places=2)

    def test_breakeven_distance_positive(self):
        d = compute_breakeven_diversion_distance(
            spot_price_usd_per_mt=2450.0,
            secondary_price_factor=0.865,
            haulage_cost_usd_per_mt_km=0.18,
            tonnage_mt=20.0,
        )
        self.assertGreater(d, 0.0)
        # At breakeven, haulage ≈ gain over salvage
        salvage = 2450.0 * PRIMARY_SALVAGE_FLOOR_PCT
        gain_per_mt = 2450.0 * 0.865 - salvage
        expected = round(gain_per_mt / 0.18, 1)
        self.assertAlmostEqual(d, expected, places=0)

    def test_reroute_recommended_when_shelf_life_sufficient(self):
        spoilage = self._avocado_spoilage(temp_c=10.0)  # moderate drift → still hours left
        decision = evaluate_reroute(
            container_id="CNT-AVO-01", commodity="Avocado", tonnage_mt=20.0,
            spot_price_usd_per_mt=2450.0, primary_market="Chennai Port",
            primary_eta_hours=48.0, spoilage_result=spoilage,
            candidate_markets=self._candidate_markets(),
        )
        self.assertIsInstance(decision, ArbitrageDecision)
        self.assertTrue(decision.reroute_recommended)
        self.assertGreater(decision.spoilage_arbitrage_gain_usd, 0.0)
        self.assertLess(decision.secondary_eta_hours, decision.remaining_shelf_life_hours)

    def test_no_reroute_when_all_candidates_too_far(self):
        spoilage = self._avocado_spoilage(temp_c=25.0)   # severe drift → very short shelf life
        # Build candidates with ETAs > remaining shelf life
        very_far = [
            RerouteScenario("FarMarket", distance_km=5000.0, eta_hours=999.0,
                            secondary_price_factor=0.865, haulage_cost_usd_per_mt_km=0.18),
        ]
        decision = evaluate_reroute(
            container_id="CNT-AVO-X", commodity="Avocado", tonnage_mt=20.0,
            spot_price_usd_per_mt=2450.0, primary_market="Chennai Port",
            primary_eta_hours=24.0, spoilage_result=spoilage,
            candidate_markets=very_far,
        )
        self.assertFalse(decision.reroute_recommended)
        self.assertIn("No reachable", decision.recommendation_reason)

    def test_primary_salvage_floor_applied_correctly(self):
        spoilage = self._avocado_spoilage(temp_c=10.0)
        decision = evaluate_reroute(
            container_id="CNT-AVO-01", commodity="Avocado", tonnage_mt=10.0,
            spot_price_usd_per_mt=2450.0, primary_market="Chennai Port",
            primary_eta_hours=48.0, spoilage_result=spoilage,
            candidate_markets=self._candidate_markets(),
        )
        expected_salvage = round(2450.0 * 10.0 * PRIMARY_SALVAGE_FLOOR_PCT, 2)
        self.assertAlmostEqual(decision.primary_net_value_usd, expected_salvage, places=2)

    def test_validation_errors(self):
        spoilage = self._avocado_spoilage()
        with self.assertRaises(ValueError):
            evaluate_reroute("C1", "Avocado", tonnage_mt=0, spot_price_usd_per_mt=2450.0,
                             primary_market="X", primary_eta_hours=24.0,
                             spoilage_result=spoilage, candidate_markets=self._candidate_markets())
        with self.assertRaises(ValueError):
            evaluate_reroute("C1", "Avocado", tonnage_mt=20.0, spot_price_usd_per_mt=2450.0,
                             primary_market="X", primary_eta_hours=24.0,
                             spoilage_result=spoilage, candidate_markets=[])
        with self.assertRaises(ValueError):
            compute_haulage_cost(-10.0, 20.0, 0.18)

    def test_build_fleet_arbitrage_report_end_to_end(self):
        sim = IoTSimulator(seed=2026)
        events = sim.simulate_fleet(default_fleet_configs(), steps=20, interval_minutes=15)
        valid, _ = parse_telemetry_records(events)
        fleet_spoilage = compute_fleet_spoilage(valid)
        pricing_rows = load_commodity_pricing()
        decisions = build_fleet_arbitrage_report(fleet_spoilage, pricing_rows)

        self.assertGreaterEqual(len(decisions), 2)
        gains = [d.spoilage_arbitrage_gain_usd for d in decisions]
        self.assertEqual(gains, sorted(gains, reverse=True))
        for d in decisions:
            self.assertGreater(d.spot_price_usd_per_mt, 0)
            self.assertGreater(d.tonnage_mt, 0)


if __name__ == "__main__":
    unittest.main()
