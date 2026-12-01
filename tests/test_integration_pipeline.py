"""
test_integration_pipeline.py – End-to-end integration and edge-case tests
across authentication, role routing, spoilage arbitrage, sensor calibration,
data quality contracts, ESG sustainability, and CSV/audit report exports.
"""

import os
import sys
import unittest
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from auth import authenticate_user, get_demo_accounts
from audit_logger import authorize_action, GLOBAL_AUDIT_LEDGER
from iot_simulator import generate_fleet_telemetry
from spoilage_arbitrage import (
    calculate_spoilage_rate_multiplier,
    compute_fleet_arbitrage_summary,
)
from sensor_calibration import calibrate_fleet_telemetry
from data_quality import validate_telemetry_packet, audit_dataset_quality
from tax_fuel_optimizer import compute_fiscal_arbitrage_breakdown
from monte_carlo_risk import MonteCarloConfig, simulate_spoilage_var
from esg_sustainability import compute_fleet_esg_summary, generate_esg_executive_report
from reports import generate_fleet_csv, generate_audit_report
from arbitrage import calculate_crop_suitability, COLS
from economics import compute_location_economic_rankings
from geofencing import audit_fleet_geofencing
from profiler import audit_pipeline_sla_benchmarks


class TestEndToEndIntegrationAndEdgeCases(unittest.TestCase):

    def test_demo_accounts_authenticate_and_match_rbac(self):
        demos = get_demo_accounts()
        self.assertEqual(len(demos), 3)

        expected_roles = {"Commodities Trader", "Agronomist", "Supply Chain Analyst"}
        authenticated_roles = set()
        for info in demos.values():
            ok, user_data, _ = authenticate_user(info["email"], info["password"])
            self.assertTrue(ok, f"Demo login failed for {info['email']}")
            authenticated_roles.add(user_data["role"])
        self.assertEqual(authenticated_roles, expected_roles)

        # Verify RBAC blocks cross-role actions
        allowed = authorize_action("anita@atmosync.org", "Supply Chain Analyst",
                                   "EXPORT_COMPLIANCE_REPORT", "RPT-001", "Supply Chain Analyst")
        blocked = authorize_action("anita@atmosync.org", "Supply Chain Analyst",
                                   "EXECUTE_TRADER_REROUTE", "CONT-001", "Commodities Trader")
        self.assertTrue(allowed)
        self.assertFalse(blocked)
        self.assertTrue(GLOBAL_AUDIT_LEDGER.get_audit_summary()["chain_integrity_verified"])

    def test_trader_end_to_end_arbitrage_to_export_pipeline(self):
        raw_fleet = generate_fleet_telemetry(num_containers=6)
        arbitrage_df = compute_fleet_arbitrage_summary(raw_fleet)
        self.assertEqual(len(arbitrage_df), 6)

        first = arbitrage_df.iloc[0]
        fiscal = compute_fiscal_arbitrage_breakdown(
            container_id=first["container_id"],
            target_market=str(first["secondary_destination"]),
            target_state="Maharashtra",
            distance_km=float(first["dist_to_secondary_km"]),
            gross_salvage_usd=float(first["secondary_net_value_usd"]),
        )
        self.assertLessEqual(fiscal.net_realized_arbitrage_usd, fiscal.gross_salvage_value_usd)

        var_res = simulate_spoilage_var(MonteCarloConfig(
            commodity=str(first["commodity"]),
            cargo_value_usd=float(first["cargo_value_usd"]),
            transit_hours=float(first["hours_to_primary_market"]),
            n_simulations=200,
        ))
        self.assertGreaterEqual(var_res.var_99_usd, var_res.var_95_usd)

        csv_out = generate_fleet_csv(arbitrage_df)
        self.assertIn("container_id", csv_out)
        self.assertIn(first["container_id"], csv_out)

    def test_supply_chain_calibration_quality_and_esg_pipeline(self):
        raw_fleet = generate_fleet_telemetry(num_containers=5)
        arbitrage_df = compute_fleet_arbitrage_summary(raw_fleet)

        cal_df, cal_audit = calibrate_fleet_telemetry(arbitrage_df)
        self.assertEqual(cal_audit["total_packets"], 5)
        self.assertIn("calibrated_temp_celsius", cal_df.columns)

        scorecard = audit_dataset_quality(arbitrage_df)
        self.assertEqual(scorecard.total_records_checked, 5)
        self.assertGreaterEqual(scorecard.data_quality_score_pct, 0.0)

        esg = compute_fleet_esg_summary(arbitrage_df)
        report_md = generate_esg_executive_report(esg)
        self.assertIn("CO2e", report_md)

        audit_rpt = generate_audit_report(arbitrage_df, auditor_name="Integration Suite")
        self.assertEqual(len(audit_rpt["integrity_hash"]), 64)
        self.assertIn("Integration Suite", audit_rpt["markdown_content"])

    def test_spoilage_multiplier_edge_cases(self):
        # Unknown commodity falls back cleanly instead of raising KeyError
        unknown_mult = calculate_spoilage_rate_multiplier("Unknown Fruit", 5.0, 90.0)
        self.assertGreaterEqual(unknown_mult, 1.0)

        # Freezing / below-ideal temperature does not drop multiplier below 1.0
        cold_mult = calculate_spoilage_rate_multiplier("Hass Avocados", -2.0, 90.0)
        self.assertEqual(cold_mult, 1.0)

        # Extreme heat + dry air significantly accelerates decay
        extreme_mult = calculate_spoilage_rate_multiplier("Strawberries", 32.0, 35.0)
        self.assertGreater(extreme_mult, 4.0)

    def test_telemetry_contract_rejects_out_of_range_packets(self):
        bad_packet = {
            "container_id": "BAD-01",
            "commodity": "Hass Avocados",
            "internal_temp_celsius": 110.0,     # Physically impossible for produce cold-chain
            "internal_humidity_percent": 140.0, # Above 100%
            "vibration_g": 0.5,
            "cargo_tonnage": -5.0,              # Negative weight
            "cargo_value_usd": 10000.0,
        }
        res = validate_telemetry_packet(bad_packet)
        self.assertFalse(res.is_valid)
        self.assertGreaterEqual(len(res.violations), 2)

    def test_empty_fleet_arbitrage_summary_edge_case(self):
        empty_df = pd.DataFrame()
        res = compute_fleet_arbitrage_summary(empty_df)
        self.assertTrue(res.empty)

    def test_agronomist_csi_to_economic_rankings_pipeline(self):
        weather_df = pd.DataFrame([
            {"location_name": "Nashik", "region": "Maharashtra", "latitude": 20.0, "longitude": 73.78,
             COLS["temp"]: 25.0, COLS["hum"]: 65.0, COLS["rain"]: 4.0, COLS["uv"]: 6.0},
            {"location_name": "Jaisalmer", "region": "Rajasthan", "latitude": 26.9, "longitude": 70.9,
             COLS["temp"]: 42.0, COLS["hum"]: 20.0, COLS["rain"]: 0.0, COLS["uv"]: 10.0},
        ])
        weather_df["csi"] = calculate_crop_suitability(weather_df, "Rice")
        weather_df["temp"] = weather_df[COLS["temp"]]
        rankings = compute_location_economic_rankings(weather_df, crop="Rice", base_loc_name="Jaisalmer", farm_size_ha=4.0)
        self.assertFalse(rankings.empty)
        self.assertIn("net_profit_inr", rankings.columns)
        self.assertEqual(rankings.iloc[0]["location_name"], "Nashik")

    def test_supply_chain_geofencing_and_sla_pipeline(self):
        fleet = generate_fleet_telemetry(num_containers=4)
        geo_results, geo_summary = audit_fleet_geofencing(fleet)
        self.assertEqual(len(geo_results), 4)
        self.assertIn("compliance_rate_pct", geo_summary)

        sla = audit_pipeline_sla_benchmarks(num_runs=15)
        self.assertTrue(sla["kinetics_sla_compliant"])
        self.assertTrue(sla["geospatial_sla_compliant"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
