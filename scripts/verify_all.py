"""
AtmoSync: Micro-Climate Arbitrage Analytics
Script: scripts/verify_all.py
Description: Single-command verification runner that executes all Week 2-4
             stdlib unittest suites plus the pipeline healthcheck and reports
             a structured pass/fail summary.
"""

import io
import json
from pathlib import Path
import sys
import unittest
from typing import Any, Dict, List

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.run_pipeline import run_healthcheck

WEEK_2_TO_4_TEST_MODULES: List[str] = [
    "tests.test_climate_telemetry",
    "tests.test_iot_simulator",
    "tests.test_snowflake_schema",
    "tests.test_dbt_staging",
    "tests.test_mid_project_validation",
    "tests.test_warehouse_loader",
    "tests.test_telemetry_stream",
    "tests.test_climate_report",
    "tests.test_telemetry_view",
    "tests.test_spoilage_engine",
    "tests.test_reroute_optimizer",
    "tests.test_dbt_marts",
    "tests.test_kafka_stream",
    "tests.test_arbitrage_view",
    "tests/test_integration_pipeline.py",
    "tests.test_snowflake_optimization",
    "tests.test_alert_dispatcher",
    "tests.test_run_pipeline",
    "tests.test_report_exporter",
    "tests.test_evaluate_arbitrage_model",
]


def _normalize_module_name(entry: str) -> str:
    if entry.endswith(".py"):
        return entry[:-3].replace("/", ".")
    return entry


def run_all_verifications(include_self_test: bool = False) -> Dict[str, Any]:
    """Runs all Week 2-4 unit/integration suites and pipeline healthcheck."""
    modules = [_normalize_module_name(m) for m in WEEK_2_TO_4_TEST_MODULES]
    if include_self_test:
        modules.append("tests.test_verify_all")

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for mod in modules:
        suite.addTests(loader.loadTestsFromName(mod))

    stream = io.StringIO()
    runner = unittest.TextTestRunner(stream=stream, verbosity=0)
    result = runner.run(suite)

    health = run_healthcheck(REPO_ROOT)

    return {
        "modules_loaded": len(modules),
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "tests_passed": result.wasSuccessful(),
        "pipeline_healthy": health["healthy"],
        "overall_ok": result.wasSuccessful() and health["healthy"],
    }


def main() -> int:
    summary = run_all_verifications()
    print(json.dumps(summary, indent=2))
    return 0 if summary["overall_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
