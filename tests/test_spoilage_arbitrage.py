"""
Unit tests for src/iot_simulator.py and src/spoilage_arbitrage.py
Tests IoT streaming telemetry generation, Arrhenius spoilage decay multipliers,
and Spoilage Arbitrage dollar capture decision logic.
"""

import sys
import unittest
from pathlib import Path
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from iot_simulator import generate_fleet_telemetry
from spoilage_arbitrage import (
    calculate_spoilage_rate_multiplier,
    evaluate_container_arbitrage,
    compute_fleet_arbitrage_summary,
)


class TestSpoilageArbitrage(unittest.TestCase):

    def test_iot_telemetry_generation(self):
        df = generate_fleet_telemetry(num_containers=6)
        self.assertEqual(len(df), 6)
        expected_cols = [
            "container_id", "commodity", "cargo_tonnage", "cargo_value_usd",
            "internal_temp_celsius", "internal_humidity_percent", "vibration_g",
            "hours_to_primary_market", "hours_to_secondary_market"
        ]
        for col in expected_cols:
            self.assertIn(col, df.columns)

    def test_spoilage_rate_multiplier_normal(self):
        mult = calculate_spoilage_rate_multiplier("Hass Avocados", internal_temp_c=5.5, internal_hum=90.0)
        self.assertEqual(mult, 1.0)

    def test_spoilage_rate_multiplier_elevated_temperature(self):
        mult = calculate_spoilage_rate_multiplier("Hass Avocados", internal_temp_c=17.0, internal_hum=90.0)
        self.assertTrue(2.0 <= mult <= 2.5)

    def test_spoilage_arbitrage_decision_logic(self):
        test_container = pd.Series({
            "container_id": "CONT-TEST-001",
            "commodity": "Hass Avocados",
            "cargo_tonnage": 20.0,
            "cargo_value_usd": 64000.0,
            "origin": "Ratnagiri",
            "primary_destination": "New Delhi",
            "secondary_destination": "Pune",
            "internal_temp_celsius": 17.5,
            "internal_humidity_percent": 60.0,
            "hours_to_primary_market": 60.0,
            "hours_to_secondary_market": 4.5,
            "dist_to_secondary_km": 250.0,
        })

        result = evaluate_container_arbitrage(test_container)
        self.assertIn("hours_remaining_shelf_life", result)
        self.assertIn("spoilage_arbitrage_gain_usd", result)
        self.assertEqual(result["action_decision"], "URGENT_REROUTE_RECOMMENDED")
        self.assertGreater(result["spoilage_arbitrage_gain_usd"], 10000.0)

    def test_fleet_arbitrage_summary(self):
        df = generate_fleet_telemetry(num_containers=4)
        summary = compute_fleet_arbitrage_summary(df)
        self.assertEqual(len(summary), 4)
        self.assertIn("action_decision", summary.columns)
        self.assertIn("spoilage_arbitrage_gain_usd", summary.columns)


if __name__ == "__main__":
    unittest.main(verbosity=2)
