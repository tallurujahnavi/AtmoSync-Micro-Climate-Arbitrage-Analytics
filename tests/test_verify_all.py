"""Unit tests for scripts/verify_all.py project verification runner."""

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from scripts.verify_all import WEEK_2_TO_4_TEST_MODULES, run_all_verifications


class TestVerifyAll(unittest.TestCase):
    def test_all_listed_test_modules_exist(self) -> None:
        self.assertGreaterEqual(len(WEEK_2_TO_4_TEST_MODULES), 20)
        for mod in WEEK_2_TO_4_TEST_MODULES:
            rel = mod[:-3] if mod.endswith(".py") else mod.replace(".", "/")
            self.assertTrue((REPO_ROOT / f"{rel}.py").exists(), f"Missing {rel}.py")

    def test_run_all_verifications_passes(self) -> None:
        summary = run_all_verifications(include_self_test=False)
        self.assertTrue(summary["tests_passed"])
        self.assertTrue(summary["pipeline_healthy"])
        self.assertTrue(summary["overall_ok"])
        self.assertEqual(summary["failures"], 0)
        self.assertEqual(summary["errors"], 0)
        self.assertGreaterEqual(summary["tests_run"], 90)


if __name__ == "__main__":
    unittest.main()
