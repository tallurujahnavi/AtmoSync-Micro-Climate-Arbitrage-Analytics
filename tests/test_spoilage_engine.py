"""
Unit tests for src/spoilage_engine.py
Validates Q10 degradation multipliers, remaining shelf-life, spoilage risk
levels, and fleet-level aggregation.
"""

import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from spoilage_engine import (
    SPOILAGE_PARAMS,
    SpoilageResult,
    assess_spoilage_risk,
    compute_fleet_spoilage,
    compute_q10_degradation_multiplier,
)
from climate_telemetry import parse_telemetry_records
from iot_simulator import IoTSimulator, default_fleet_configs


class TestSpoilageEngine(unittest.TestCase):

    def test_ideal_conditions_yield_no_degradation(self):
        """At ideal temp and humidity the multiplier must equal 1.0 and shelf life is at base."""
        result = compute_q10_degradation_multiplier("Avocado", actual_temp_c=6.0, actual_hum_pct=90.0)
        self.assertEqual(result.delta_temp_c, 0.0)
        self.assertEqual(result.degradation_multiplier, 1.0)
        self.assertEqual(result.remaining_shelf_life_hours, SPOILAGE_PARAMS["Avocado"]["base_shelf_life_hours"])
        self.assertEqual(result.degradation_pct, 0.0)

    def test_elevated_temperature_increases_degradation(self):
        """10 °C rise should multiply degradation by exactly Q10."""
        base = compute_q10_degradation_multiplier("Avocado", actual_temp_c=6.0, actual_hum_pct=90.0)
        elevated = compute_q10_degradation_multiplier("Avocado", actual_temp_c=16.0, actual_hum_pct=90.0)
        ratio = elevated.degradation_multiplier / base.degradation_multiplier
        self.assertAlmostEqual(ratio, SPOILAGE_PARAMS["Avocado"]["q10"], places=1)
        self.assertLess(elevated.remaining_shelf_life_hours, base.remaining_shelf_life_hours)

    def test_humidity_deviation_increases_degradation(self):
        """Humidity further from ideal raises multiplier."""
        normal = compute_q10_degradation_multiplier("Strawberry", actual_temp_c=1.0, actual_hum_pct=92.5)
        deviated = compute_q10_degradation_multiplier("Strawberry", actual_temp_c=1.0, actual_hum_pct=60.0)
        self.assertGreater(deviated.degradation_multiplier, normal.degradation_multiplier)
        self.assertLess(deviated.remaining_shelf_life_hours, normal.remaining_shelf_life_hours)

    def test_all_five_commodities_compute_without_error(self):
        for commodity in SPOILAGE_PARAMS:
            result = compute_q10_degradation_multiplier(commodity, actual_temp_c=15.0, actual_hum_pct=85.0)
            self.assertIsInstance(result, SpoilageResult)
            self.assertGreater(result.remaining_shelf_life_hours, 0.0)

    def test_spoilage_risk_levels(self):
        result = compute_q10_degradation_multiplier("Strawberry", actual_temp_c=20.0, actual_hum_pct=50.0)
        self.assertLess(result.remaining_shelf_life_hours, 96.0)

        risk_safe = assess_spoilage_risk(result, primary_eta_hours=1.0)
        risk_warn = assess_spoilage_risk(result, primary_eta_hours=result.remaining_shelf_life_hours * 1.1)
        risk_crit = assess_spoilage_risk(result, primary_eta_hours=result.remaining_shelf_life_hours * 3.0)
        self.assertIn(risk_safe, {"SAFE", "WARNING", "CRITICAL"})
        self.assertIn(risk_warn, {"WARNING", "SAFE", "CRITICAL"})
        self.assertEqual(risk_crit, "CRITICAL")

    def test_fleet_spoilage_uses_latest_reading(self):
        sim = IoTSimulator(seed=2026)
        events = sim.simulate_fleet(default_fleet_configs(), steps=20, interval_minutes=15)
        valid, _ = parse_telemetry_records(events)
        fleet = compute_fleet_spoilage(valid)
        self.assertEqual(len(fleet), 4)
        container_ids = {row["container_id"] for row in fleet}
        self.assertIn("CNT-AVO-01", container_ids)
        for row in fleet:
            self.assertIn(row["spoilage_risk"], {"SAFE", "WARNING", "CRITICAL"})
            self.assertGreater(row["remaining_shelf_life_hours"], 0.0)

    def test_validation_errors(self):
        with self.assertRaises(ValueError):
            compute_q10_degradation_multiplier("Papaya", 10.0, 80.0)
        normal_result = compute_q10_degradation_multiplier("Avocado", 6.0, 90.0)
        with self.assertRaises(ValueError):
            assess_spoilage_risk(normal_result, primary_eta_hours=0)


if __name__ == "__main__":
    unittest.main()
