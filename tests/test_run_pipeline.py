"""Unit tests for Week 4 Day 3 orchestrated pipeline runner & healthcheck."""

from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.run_pipeline import main, run_healthcheck, run_scheduled_pipeline


class TestRunPipeline(unittest.TestCase):
    def test_run_healthcheck_passes(self) -> None:
        health = run_healthcheck(REPO_ROOT)
        self.assertTrue(health["healthy"])
        self.assertEqual(health["missing_files"], [])
        self.assertEqual(health["pricing_rows_loaded"], 15)
        self.assertTrue(health["stream_all_groups_within_sla"])
        self.assertEqual(health["stream_max_final_lag"], 0)

    def test_run_scheduled_pipeline_and_writes_summary(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            summary = run_scheduled_pipeline(
                steps_per_container=16,
                seed=2026,
                dry_run_alerts=True,
                output_dir=tmpdir,
                repo_root=REPO_ROOT,
            )
            self.assertEqual(summary["status"], "OK")
            self.assertEqual(summary["events_simulated"], 64)
            self.assertEqual(summary["valid_records"], 64)
            self.assertEqual(summary["dlq_count"], 0)
            self.assertTrue(summary["stream_healthy"])
            self.assertEqual(summary["containers_scored"], 4)
            self.assertGreaterEqual(summary["reroutes_recommended"], 1)
            self.assertGreater(summary["total_arbitrage_gain_usd"], 0.0)
            self.assertTrue(Path(summary["summary_file"]).exists())

    def test_cli_entrypoints_and_validation(self) -> None:
        self.assertEqual(main(["--healthcheck"]), 0)
        self.assertEqual(main(["--steps", "8", "--seed", "99"]), 0)
        with self.assertRaises(ValueError):
            run_scheduled_pipeline(steps_per_container=0)


if __name__ == "__main__":
    unittest.main()
