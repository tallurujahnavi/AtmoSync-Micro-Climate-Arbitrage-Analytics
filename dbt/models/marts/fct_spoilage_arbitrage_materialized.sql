{{
  config(
    materialized='incremental',
    unique_key='container_id',
    incremental_strategy='merge',
    cluster_by=['commodity', 'spoilage_risk_tier', 'TO_DATE(event_timestamp)'],
    tags=['marts', 'snowflake_optimized', 'week4']
  )
}}

-- ============================================================================
-- Model  : fct_spoilage_arbitrage_materialized
-- Layer  : Marts (Snowflake Clustered & Incremental)
-- Purpose: Production serving model for low-latency BI and alert dispatching.
--          Applies Snowflake micro-partition clustering on commodity,
--          spoilage_risk_tier, and event date, with incremental merge on
--          container_id to avoid full-table scans on every dashboard refresh.
-- ============================================================================

WITH base_arbitrage AS (
    SELECT
        event_id,
        container_id,
        event_timestamp,
        TO_DATE(event_timestamp)          AS event_date,
        commodity,
        tonnage_mt,
        route_name,
        origin,
        destination,
        progress_pct,
        temperature_c,
        humidity_pct,
        degradation_multiplier,
        remaining_shelf_life_hours,
        value_retention_ratio,
        primary_cargo_value_usd,
        secondary_market,
        reroute_distance_km,
        haulage_cost_usd,
        secondary_revenue_usd,
        net_arbitrage_gain_usd,
        reroute_recommended,
        spoilage_risk_tier,
        dbt_loaded_at
    FROM {{ ref('fct_spoilage_arbitrage') }}

    {% if is_incremental() %}
    WHERE dbt_loaded_at > (
        SELECT COALESCE(MAX(dbt_loaded_at), '1900-01-01'::TIMESTAMP_NTZ)
        FROM {{ this }}
    )
    {% endif %}
)

SELECT
    *,
    CASE
        WHEN reroute_recommended AND spoilage_risk_tier IN ('HIGH', 'CRITICAL')
            THEN 'IMMEDIATE_DIVERT'
        WHEN reroute_recommended
            THEN 'OPPORTUNISTIC_DIVERT'
        ELSE 'HOLD_PRIMARY'
    END AS dispatch_priority
FROM base_arbitrage
