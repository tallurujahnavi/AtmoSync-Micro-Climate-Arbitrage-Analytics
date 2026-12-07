"""Unit tests for Week 4 Day 5 arbitrage model evaluation & summary report."""

from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.evaluate_arbitrage_model import (
    evaluate_across_seeds,
    render_evaluation_markdown,
    write_evaluation_report,
)


class TestEvaluateArbitrageModel(unittest.TestCase):
    def test_evaluate_across_seeds_and_render_markdown(self) -> None:
        results = evaluate_across_seeds(seeds=(101, 2026), steps=12)
        self.assertEqual(len(results["seed_runs"]), 2)
        self.assertEqual(len(results["commodity_sensitivity"]), 5)
        self.assertTrue(results["stream_benchmark"]["all_groups_within_sla"])

        md = render_evaluation_markdown(results)
        self.assertIn("Multi-Seed Fleet Arbitrage Evaluation", md)
        self.assertIn("Strawberry", md)
        self.assertIn("Avocado", md)

    def test_report_file_exists_and_write_works(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            out = write_evaluation_report(Path(tmpdir) / "eval.md")
            self.assertTrue(out.exists())
            self.assertIn("Streaming Throughput", out.read_text(encoding="utf-8"))

        repo_report = REPO_ROOT / "reports" / "model_evaluation_summary.md"
        self.assertTrue(repo_report.exists(), "Expected committed evaluation report")


if __name__ == "__main__":
    unittest.main()
