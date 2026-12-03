"""Unit tests for Week 4 Day 1 Snowflake clustering keys & materialized views."""

from pathlib import Path
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
DBT_MAT_SQL = (
    REPO_ROOT / "dbt" / "models" / "marts" / "fct_spoilage_arbitrage_materialized.sql"
)
SNOWFLAKE_OPT_SQL = REPO_ROOT / "sql" / "snowflake_optimization.sql"


class TestSnowflakeOptimization(unittest.TestCase):
    def test_dbt_materialized_model_has_incremental_and_cluster_by(self) -> None:
        self.assertTrue(DBT_MAT_SQL.exists(), f"Missing {DBT_MAT_SQL}")
        sql = DBT_MAT_SQL.read_text(encoding="utf-8")

        self.assertIn("materialized='incremental'", sql)
        self.assertIn("cluster_by=['commodity', 'spoilage_risk_tier'", sql)
        self.assertIn("ref('fct_spoilage_arbitrage')", sql)
        self.assertIn("is_incremental()", sql)
        self.assertIn("dispatch_priority", sql)
        for priority in ("IMMEDIATE_DIVERT", "OPPORTUNISTIC_DIVERT", "HOLD_PRIMARY"):
            self.assertIn(priority, sql)

    def test_snowflake_optimization_sql_defines_clustering_and_mvs(self) -> None:
        self.assertTrue(SNOWFLAKE_OPT_SQL.exists(), f"Missing {SNOWFLAKE_OPT_SQL}")
        sql = SNOWFLAKE_OPT_SQL.read_text(encoding="utf-8")

        self.assertIn("USE DATABASE ATMOSYNC_DWH;", sql)
        self.assertIn("ALTER TABLE MARTS.FCT_CONTAINER_CLIMATE_HEALTH", sql)
        self.assertIn("ALTER TABLE MARTS.FCT_SPOILAGE_ARBITRAGE", sql)
        self.assertIn("CLUSTER BY", sql)
        self.assertIn("CREATE OR REPLACE MATERIALIZED VIEW MARTS.MV_ACTIVE_REROUTE_OPPORTUNITIES", sql)
        self.assertIn("CREATE OR REPLACE MATERIALIZED VIEW MARTS.MV_COMMODITY_RISK_SUMMARY", sql)
        self.assertIn("TO ROLE ATMOSYNC_BI_READER", sql)


if __name__ == "__main__":
    unittest.main()
