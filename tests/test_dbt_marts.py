"""
tests/test_dbt_marts.py
=======================
Unit tests for the Week 3 Day 3 dbt Marts layer.

Validates the structure, SQL logic, and cross-reference integrity of:
  - dbt/models/marts/fct_spoilage_arbitrage.sql
  - dbt/models/marts/schema.yml

All tests use only Python stdlib (pathlib, re, unittest, yaml-free parsing)
so they run without dbt or Snowflake installed.
"""

import re
import unittest
from pathlib import Path

# ── Paths ──────────────────────────────────────────────────────────────────
REPO_ROOT   = Path(__file__).resolve().parent.parent
MARTS_DIR   = REPO_ROOT / "dbt" / "models" / "marts"
SQL_FILE    = MARTS_DIR / "fct_spoilage_arbitrage.sql"
SCHEMA_FILE = MARTS_DIR / "schema.yml"


def _sql() -> str:
    return SQL_FILE.read_text(encoding="utf-8")


def _schema() -> str:
    return SCHEMA_FILE.read_text(encoding="utf-8")


class TestFctSpoilageArbitrageSQL(unittest.TestCase):
    """Structural and logic checks on fct_spoilage_arbitrage.sql."""

    def test_file_exists(self):
        self.assertTrue(SQL_FILE.exists(), f"SQL file not found: {SQL_FILE}")

    def test_upstream_refs_present(self):
        """Must reference both staging models."""
        sql = _sql()
        self.assertIn("ref('stg_telemetry_enriched')", sql,
                      "Missing ref to stg_telemetry_enriched")
        self.assertIn("ref('stg_commodity_pricing')", sql,
                      "Missing ref to stg_commodity_pricing")

    def test_q10_power_formula_present(self):
        """Q10 degradation must use POWER(q10_factor, ...)."""
        sql = _sql()
        self.assertIn("POWER(", sql, "POWER() function not found in SQL")
        self.assertIn("q10_factor", sql, "q10_factor column not referenced")
        self.assertIn("/ 10.0", sql, "Q10 temperature delta division by 10 missing")

    def test_humidity_multiplier_formula_present(self):
        """Humidity penalty 1 + alpha * |RH - ideal| must appear."""
        sql = _sql()
        self.assertIn("humidity_sensitivity_alpha", sql)
        self.assertIn("ABS(", sql, "ABS() not found — humidity deviation missing")

    def test_haulage_cost_formula_present(self):
        """Haulage cost must multiply distance × tonnage × cost_per_mt_km."""
        sql = _sql()
        self.assertIn("haulage_cost_usd_per_mt_km", sql)
        self.assertIn("tonnage_mt", sql)

    def test_secondary_market_tier_filter(self):
        """Must filter stg_commodity_pricing to SECONDARY tier only."""
        sql = _sql()
        self.assertIn("'SECONDARY'", sql,
                      "SECONDARY market_tier filter missing from SQL")

    def test_reroute_recommended_conditions(self):
        """reroute_recommended must gate on net gain > 0 AND shelf life > 12h."""
        sql = _sql()
        self.assertIn("> 0", sql, "Positive net gain condition missing")
        self.assertIn("12.0", sql,
                      "12-hour shelf-life floor condition missing")

    def test_spoilage_risk_tier_case_statement(self):
        """CASE statement must emit exactly four risk tiers."""
        sql = _sql()
        for tier in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
            self.assertIn(f"'{tier}'", sql,
                          f"Risk tier '{tier}' not found in CASE statement")

    def test_row_number_deduplication_present(self):
        """ROW_NUMBER() OVER (...) must deduplicate to best secondary market."""
        sql = _sql()
        self.assertIn("ROW_NUMBER()", sql,
                      "ROW_NUMBER() deduplication missing")
        self.assertIn("net_arbitrage_gain_usd DESC", sql,
                      "Ordering by net_arbitrage_gain_usd DESC missing")

    def test_distance_uses_111_km_per_degree(self):
        """Euclidean distance approximation must use the 111 km/degree constant."""
        sql = _sql()
        self.assertIn("111.0", sql,
                      "111.0 km-per-degree constant missing from distance calc")

    def test_remaining_shelf_life_clamped_at_zero(self):
        """GREATEST(0.0, ...) must guard remaining_shelf_life_hours."""
        sql = _sql()
        self.assertIn("GREATEST(", sql, "GREATEST() clamp not found")

    def test_final_select_key_columns_present(self):
        """Final SELECT must expose all primary business columns."""
        sql = _sql()
        required_columns = [
            "container_id",
            "net_arbitrage_gain_usd",
            "reroute_recommended",
            "spoilage_risk_tier",
            "degradation_multiplier",
            "remaining_shelf_life_hours",
            "secondary_market",
            "haulage_cost_usd",
            "dbt_loaded_at",
        ]
        for col in required_columns:
            self.assertIn(col, sql, f"Column '{col}' missing from final SELECT")

    def test_no_hardcoded_database_references(self):
        """SQL must not hardcode a Snowflake database or schema name."""
        sql = _sql()
        # ref() and source() macros are acceptable; raw DB.SCHEMA.TABLE is not
        self.assertNotRegex(
            sql,
            r"\bATMOSYNC\b",
            "Hardcoded ATMOSYNC database reference found — use ref() instead",
        )

    def test_cte_names_match_pipeline_steps(self):
        """Expected CTE names must be declared in order."""
        sql = _sql()
        for cte in ("enriched", "q10_degradation", "shelf_life",
                    "secondary_markets", "arbitrage_candidates", "ranked"):
            self.assertIn(cte, sql, f"CTE '{cte}' not found in SQL")


class TestMartSchemaYml(unittest.TestCase):
    """Validate dbt/models/marts/schema.yml structure without a YAML parser."""

    def test_file_exists(self):
        self.assertTrue(SCHEMA_FILE.exists(),
                        f"schema.yml not found: {SCHEMA_FILE}")

    def test_model_name_declared(self):
        schema = _schema()
        self.assertIn("fct_spoilage_arbitrage", schema,
                      "Model name not declared in schema.yml")

    def test_version_field_present(self):
        schema = _schema()
        self.assertIn("version: 2", schema, "schema.yml must declare version: 2")

    def test_required_columns_documented(self):
        schema = _schema()
        required_cols = [
            "container_id",
            "event_id",
            "commodity",
            "net_arbitrage_gain_usd",
            "reroute_recommended",
            "spoilage_risk_tier",
            "degradation_multiplier",
            "remaining_shelf_life_hours",
            "dbt_loaded_at",
        ]
        for col in required_cols:
            self.assertIn(col, schema,
                          f"Column '{col}' not documented in schema.yml")

    def test_container_id_has_unique_test(self):
        """container_id must be declared unique (one row per container)."""
        schema = _schema()
        # Find the container_id block and check unique appears nearby
        idx = schema.find("container_id")
        self.assertGreater(idx, -1, "container_id not in schema.yml")
        nearby = schema[idx: idx + 200]
        self.assertIn("unique", nearby,
                      "container_id missing 'unique' dbt test in schema.yml")

    def test_commodity_accepted_values_test(self):
        """commodity column must carry an accepted_values test."""
        schema = _schema()
        self.assertIn("accepted_values", schema,
                      "No accepted_values test found in schema.yml")
        for commodity in ("Avocado", "Banana", "Mango", "Strawberry", "Tomato"):
            self.assertIn(commodity, schema,
                          f"Commodity '{commodity}' missing from accepted_values")

    def test_spoilage_risk_tier_accepted_values(self):
        """spoilage_risk_tier must have accepted_values: LOW/MEDIUM/HIGH/CRITICAL."""
        schema = _schema()
        for tier in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
            self.assertIn(tier, schema,
                          f"Risk tier '{tier}' missing from schema.yml")

    def test_materialized_table_config(self):
        """Model config must set materialized: table."""
        schema = _schema()
        self.assertIn("materialized: table", schema,
                      "materialized: table config missing from schema.yml")

    def test_marts_tag_present(self):
        """Model must carry the 'marts' tag for dbt selector support."""
        schema = _schema()
        self.assertIn("marts", schema, "'marts' tag missing from schema.yml")


class TestMartsCrossReferences(unittest.TestCase):
    """Cross-check that mart SQL column names match schema.yml documentation."""

    def test_all_schema_columns_appear_in_sql(self):
        """Every column declared in schema.yml must appear in the SQL file."""
        schema = _schema()
        sql    = _sql()

        # Extract column names from schema.yml: lines that start with '- name:'
        col_pattern = re.compile(r"^\s*-\s+name:\s+(\w+)", re.MULTILINE)
        schema_cols = col_pattern.findall(schema)

        # Skip the model-level 'name' field (fct_spoilage_arbitrage itself)
        skip = {"fct_spoilage_arbitrage"}
        missing = []
        for col in schema_cols:
            if col in skip:
                continue
            if col not in sql:
                missing.append(col)

        self.assertEqual(
            missing, [],
            f"Columns documented in schema.yml but absent from SQL: {missing}",
        )


if __name__ == "__main__":
    unittest.main()
