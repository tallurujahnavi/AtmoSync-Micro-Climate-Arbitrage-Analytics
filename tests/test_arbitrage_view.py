"""Unit tests for Week 3 Day 5 Core Spoilage Arbitrage UI dashboard view."""

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.views.arbitrage_view import prepare_spoilage_arbitrage_dashboard_data


class TestArbitrageView(unittest.TestCase):
    def test_prepare_dashboard_data_returns_expected_structure(self) -> None:
        bundle = prepare_spoilage_arbitrage_dashboard_data(steps=16, seed=2026)

        self.assertIn("kpis", bundle)
        self.assertIn("at_risk_rows", bundle)
        self.assertIn("all_decisions", bundle)

        kpis = bundle["kpis"]
        self.assertEqual(kpis["total_containers"], 4)
        self.assertGreaterEqual(kpis["reroute_recommended_count"], 1)
        self.assertGreater(kpis["total_arbitrage_gain_usd"], 0.0)
        self.assertGreaterEqual(kpis["min_remaining_shelf_life_hours"], 0.0)

        for row in bundle["all_decisions"]:
            self.assertIn("container_id", row)
            self.assertIn("best_secondary_market", row)
            self.assertIn("spoilage_arbitrage_gain_usd", row)
            self.assertIn("shelf_life_pct", row)
            self.assertGreaterEqual(row["shelf_life_pct"], 0.0)
            self.assertLessEqual(row["shelf_life_pct"], 100.0)

    def test_app_py_wires_spoilage_arbitrage_tab(self) -> None:
        app_text = (REPO_ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn("render_spoilage_arbitrage_tab", app_text)
        self.assertIn("Spoilage Arbitrage", app_text)
        self.assertIn("tabs[8]", app_text)


if __name__ == "__main__":
    unittest.main()
