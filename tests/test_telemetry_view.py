"""
Unit tests for Day 5 container telemetry dashboard data preparation and app.py wiring.
"""

import ast
import sys
import unittest
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

from views.telemetry_view import prepare_container_telemetry_dashboard_data


class TestTelemetryView(unittest.TestCase):
    def test_prepare_container_telemetry_dashboard_data_shapes_and_kpis(self):
        bundle = prepare_container_telemetry_dashboard_data(steps=16, seed=2026)
        kpis = bundle["kpis"]

        self.assertEqual(kpis["total_containers"], 4)
        self.assertEqual(kpis["total_events"], 64)
        self.assertEqual(kpis["rejected_events"], 0)
        self.assertGreaterEqual(kpis["critical_containers"], 1)
        self.assertGreaterEqual(kpis["normal_containers"], 1)
        self.assertEqual(len(bundle["route_points"]), 4)
        self.assertEqual(len(bundle["events"]), 64)
        self.assertIn("CNT-AVO-01", bundle["markdown_report"])

    def test_app_and_telemetry_view_parse_cleanly(self):
        for rel_path in ("app.py", "src/views/telemetry_view.py"):
            source = (ROOT_DIR / rel_path).read_text(encoding="utf-8")
            ast.parse(source)

        app_text = (ROOT_DIR / "app.py").read_text(encoding="utf-8")
        self.assertIn("render_container_telemetry_tab", app_text)
        self.assertIn("Container Telemetry", app_text)


if __name__ == "__main__":
    unittest.main()
