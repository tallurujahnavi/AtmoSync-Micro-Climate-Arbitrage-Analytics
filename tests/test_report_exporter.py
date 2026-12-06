"""Unit tests for Week 4 Day 4 compliance audit CSV/JSON report exporter."""

import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.report_exporter import (
    AUDIT_CSV_COLUMNS,
    export_audit_csv,
    export_audit_json,
    generate_compliance_audit_bundle,
)


class TestReportExporter(unittest.TestCase):
    def test_generate_compliance_audit_bundle_creates_csv_and_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            res = generate_compliance_audit_bundle(
                output_dir=tmpdir, steps=16, seed=2026
            )
            self.assertEqual(res["record_count"], 4)

            csv_path = Path(res["csv_path"])
            json_path = Path(res["json_path"])
            self.assertTrue(csv_path.exists())
            self.assertTrue(json_path.exists())

            with csv_path.open("r", encoding="utf-8") as fh:
                reader = list(csv.DictReader(fh))
            self.assertEqual(len(reader), 4)
            self.assertEqual(list(reader[0].keys()), AUDIT_CSV_COLUMNS)

            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(payload["container_count"], 4)
            self.assertGreaterEqual(payload["reroute_action_count"], 1)
            self.assertGreater(payload["total_recommended_arbitrage_gain_usd"], 0.0)
            self.assertEqual(payload["metadata"], {"steps": 16, "seed": 2026})

    def test_export_empty_rows_and_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            csv_file = export_audit_csv([], str(Path(tmpdir) / "empty.csv"))
            json_file = export_audit_json([], str(Path(tmpdir) / "empty.json"))
            self.assertTrue(csv_file.exists())
            self.assertTrue(json_file.exists())

        with self.assertRaises(ValueError):
            generate_compliance_audit_bundle(output_dir="unused", steps=0)


if __name__ == "__main__":
    unittest.main()
