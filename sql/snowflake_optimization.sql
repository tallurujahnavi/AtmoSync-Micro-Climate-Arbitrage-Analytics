-- ============================================================================
-- AtmoSync: Micro-Climate Arbitrage Analytics
-- File: sql/snowflake_optimization.sql
-- Purpose: Week 4 Day 1 Snowflake query optimization — micro-partition
--          clustering keys on MARTS fact tables and pre-computed materialized
--          views for sub-second dashboard and alert queries.
-- ============================================================================

USE DATABASE ATMOSYNC_DWH;
USE SCHEMA MARTS;

-- ── 1. Micro-partition Clustering Keys ─────────────────────────────────────
ALTER TABLE MARTS.FCT_CONTAINER_CLIMATE_HEALTH
    CLUSTER BY (commodity, TO_DATE(event_timestamp), container_id);

ALTER TABLE MARTS.FCT_SPOILAGE_ARBITRAGE
    CLUSTER BY (commodity, spoilage_risk_tier, TO_DATE(event_timestamp));

-- ── 2. Materialized View: Active Reroute Opportunities ─────────────────────
-- Serves the Spoilage Arbitrage UI & Webhook Alert Dispatcher without scanning
-- full historical container partitions.
CREATE OR REPLACE MATERIALIZED VIEW MARTS.MV_ACTIVE_REROUTE_OPPORTUNITIES AS
SELECT
    container_id,
    commodity,
    route_name,
    secondary_market,
    reroute_distance_km,
    remaining_shelf_life_hours,
    net_arbitrage_gain_usd,
    spoilage_risk_tier,
    event_timestamp
FROM MARTS.FCT_SPOILAGE_ARBITRAGE
WHERE reroute_recommended = TRUE
  AND net_arbitrage_gain_usd > 0;

-- ── 3. Materialized View: Commodity Risk & Arbitrage Rollup ────────────────
CREATE OR REPLACE MATERIALIZED VIEW MARTS.MV_COMMODITY_RISK_SUMMARY AS
SELECT
    commodity,
    spoilage_risk_tier,
    COUNT(*)                            AS container_count,
    AVG(degradation_multiplier)         AS avg_degradation_multiplier,
    MIN(remaining_shelf_life_hours)     AS min_remaining_shelf_life_hours,
    SUM(net_arbitrage_gain_usd)         AS total_arbitrage_gain_usd
FROM MARTS.FCT_SPOILAGE_ARBITRAGE
GROUP BY commodity, spoilage_risk_tier;

-- ── 4. RBAC Read Grants for BI & Analytics Roles ───────────────────────────
GRANT SELECT ON VIEW MARTS.MV_ACTIVE_REROUTE_OPPORTUNITIES TO ROLE ATMOSYNC_BI_READER;
GRANT SELECT ON VIEW MARTS.MV_COMMODITY_RISK_SUMMARY TO ROLE ATMOSYNC_BI_READER;
