-- ============================================================================
-- Model  : fct_spoilage_arbitrage
-- Layer  : Marts
-- Purpose: Per-container spoilage arbitrage fact table.
--          Applies Q10 Arrhenius thermal degradation kinetics and humidity
--          sensitivity to compute residual shelf-life, then evaluates whether
--          rerouting to the nearest secondary market yields a positive net
--          arbitrage gain after haulage costs are deducted.
--
-- Upstream refs:
--   stg_telemetry_enriched  — latest telemetry + pricing/profile join
--   stg_commodity_pricing   — all market tiers with effective prices
--
-- Business logic mirrors src/spoilage_engine.py and src/reroute_optimizer.py
-- so Python unit tests and SQL mart stay in sync.
-- ============================================================================

WITH enriched AS (
    SELECT * FROM {{ ref('stg_telemetry_enriched') }}
),

-- ── Step 1: Compute Q10 degradation multiplier per reading ─────────────────
-- Formula: multiplier = Q10 ^ ((T_actual - T_ideal) / 10)
-- T_ideal = midpoint of safe storage band.
-- Humidity adds an independent penalty: 1 + alpha * |RH_actual - RH_ideal|
-- where RH_ideal = midpoint of safe humidity band.
q10_degradation AS (
    SELECT
        event_id,
        container_id,
        event_timestamp,
        commodity,
        tonnage_mt,
        route_name,
        origin,
        destination,
        progress_pct,
        latitude,
        longitude,
        temperature_c,
        humidity_pct,
        vibration_g,
        compressor_status,
        door_open,
        fault_injected,
        temp_min_c,
        temp_max_c,
        hum_min_pct,
        hum_max_pct,
        spot_price_usd_per_mt,
        base_shelf_life_hours,
        q10_factor,
        humidity_sensitivity_alpha,
        haulage_cost_usd_per_mt_km,
        is_temp_excursion,
        is_hum_excursion,
        is_vibration_excursion,

        -- T_ideal: midpoint of safe storage band
        (temp_min_c + temp_max_c) / 2.0                          AS t_ideal_c,

        -- RH_ideal: midpoint of safe humidity band
        (hum_min_pct + hum_max_pct) / 2.0                        AS rh_ideal_pct,

        -- Q10 thermal multiplier: POWER(q10, delta_T / 10)
        POWER(
            q10_factor,
            (temperature_c - (temp_min_c + temp_max_c) / 2.0) / 10.0
        )                                                          AS q10_thermal_multiplier,

        -- Humidity multiplier: 1 + alpha * |RH - RH_ideal|
        1.0 + humidity_sensitivity_alpha
              * ABS(humidity_pct - (hum_min_pct + hum_max_pct) / 2.0)
                                                                   AS humidity_multiplier,

        -- Combined degradation rate
        POWER(
            q10_factor,
            (temperature_c - (temp_min_c + temp_max_c) / 2.0) / 10.0
        )
        * (
            1.0 + humidity_sensitivity_alpha
                  * ABS(humidity_pct - (hum_min_pct + hum_max_pct) / 2.0)
          )                                                         AS degradation_multiplier

    FROM enriched
    WHERE base_shelf_life_hours IS NOT NULL
      AND q10_factor             IS NOT NULL
      AND spot_price_usd_per_mt  IS NOT NULL
),

-- ── Step 2: Residual shelf-life and cargo value ────────────────────────────
-- Residual shelf life = base_shelf_life / degradation_multiplier
-- Time-in-transit consumed = progress_pct * base_shelf_life (approximation)
-- Remaining shelf life after transit = residual - transit_hours_consumed
shelf_life AS (
    SELECT
        *,

        -- Effective (degraded) shelf life for entire journey
        ROUND(base_shelf_life_hours / NULLIF(degradation_multiplier, 0), 2)
                                                        AS degraded_shelf_life_hours,

        -- Hours already consumed (progress along route)
        ROUND(progress_pct * base_shelf_life_hours / 100.0, 2)
                                                        AS transit_hours_consumed,

        -- Remaining usable shelf life on arrival
        GREATEST(
            0.0,
            ROUND(
                base_shelf_life_hours / NULLIF(degradation_multiplier, 0)
                - progress_pct * base_shelf_life_hours / 100.0,
                2
            )
        )                                               AS remaining_shelf_life_hours,

        -- Fraction of original value still recoverable at primary market
        ROUND(
            GREATEST(0.0,
                (base_shelf_life_hours / NULLIF(degradation_multiplier, 0)
                 - progress_pct * base_shelf_life_hours / 100.0)
                / NULLIF(base_shelf_life_hours, 0)
            ), 4
        )                                               AS value_retention_ratio,

        -- Gross cargo value at primary market spot price
        ROUND(tonnage_mt * spot_price_usd_per_mt, 2)   AS primary_cargo_value_usd

    FROM q10_degradation
),

-- ── Step 3: Secondary market candidates ───────────────────────────────────
-- Pull every SECONDARY market for the same commodity.
-- Distance approximation: Euclidean on lat/lon degrees (good for ≤2000 km).
-- 1 degree ≈ 111 km.
secondary_markets AS (
    SELECT
        cp.commodity,
        cp.market_name                                       AS secondary_market,
        cp.latitude                                          AS sec_lat,
        cp.longitude                                         AS sec_lon,
        cp.effective_price_usd_per_mt                        AS sec_price_usd_per_mt,
        cp.secondary_price_factor
    FROM {{ ref('stg_commodity_pricing') }} cp
    WHERE cp.market_tier = 'SECONDARY'
),

-- ── Step 4: Join containers with secondary markets; compute arbitrage ──────
-- Haulage cost = distance_km * tonnage_mt * haulage_cost_usd_per_mt_km
-- Arbitrage gain = (secondary_price - primary_price) * tonnage - haulage
-- Only emit the BEST secondary market per container (highest net gain).
arbitrage_candidates AS (
    SELECT
        s.event_id,
        s.container_id,
        s.event_timestamp,
        s.commodity,
        s.tonnage_mt,
        s.route_name,
        s.origin,
        s.destination,
        s.progress_pct,
        s.latitude                                           AS container_lat,
        s.longitude                                          AS container_lon,
        s.temperature_c,
        s.humidity_pct,
        s.compressor_status,
        s.door_open,
        s.fault_injected,
        s.is_temp_excursion,
        s.is_hum_excursion,
        s.is_vibration_excursion,
        s.t_ideal_c,
        s.q10_thermal_multiplier,
        s.humidity_multiplier,
        s.degradation_multiplier,
        s.degraded_shelf_life_hours,
        s.transit_hours_consumed,
        s.remaining_shelf_life_hours,
        s.value_retention_ratio,
        s.primary_cargo_value_usd,
        s.spot_price_usd_per_mt                             AS primary_price_usd_per_mt,
        s.haulage_cost_usd_per_mt_km,
        sm.secondary_market,
        sm.sec_lat,
        sm.sec_lon,
        sm.sec_price_usd_per_mt,

        -- Distance container → secondary market (degrees → km)
        ROUND(
            SQRT(
                POWER((s.latitude  - sm.sec_lat)  * 111.0, 2) +
                POWER((s.longitude - sm.sec_lon)  * 111.0, 2)
            ), 2
        )                                                   AS reroute_distance_km,

        -- Haulage cost (USD) for the reroute leg
        ROUND(
            SQRT(
                POWER((s.latitude  - sm.sec_lat)  * 111.0, 2) +
                POWER((s.longitude - sm.sec_lon)  * 111.0, 2)
            )
            * s.tonnage_mt * s.haulage_cost_usd_per_mt_km,
            2
        )                                                   AS haulage_cost_usd,

        -- Gross secondary market revenue
        ROUND(sm.sec_price_usd_per_mt * s.tonnage_mt, 2)   AS secondary_revenue_usd,

        -- Net arbitrage gain = secondary_revenue - primary_revenue - haulage
        ROUND(
            sm.sec_price_usd_per_mt * s.tonnage_mt
            - s.spot_price_usd_per_mt * s.tonnage_mt
            - SQRT(
                POWER((s.latitude  - sm.sec_lat)  * 111.0, 2) +
                POWER((s.longitude - sm.sec_lon)  * 111.0, 2)
              )
              * s.tonnage_mt * s.haulage_cost_usd_per_mt_km,
            2
        )                                                   AS net_arbitrage_gain_usd,

        -- Reroute recommended when net gain > 0 and shelf life > 12 h remaining
        (
            sm.sec_price_usd_per_mt * s.tonnage_mt
            - s.spot_price_usd_per_mt * s.tonnage_mt
            - SQRT(
                POWER((s.latitude  - sm.sec_lat)  * 111.0, 2) +
                POWER((s.longitude - sm.sec_lon)  * 111.0, 2)
              )
              * s.tonnage_mt * s.haulage_cost_usd_per_mt_km
        ) > 0
        AND s.remaining_shelf_life_hours > 12.0             AS reroute_recommended

    FROM shelf_life s
    JOIN secondary_markets sm
        ON s.commodity = sm.commodity
),

-- ── Step 5: Keep best secondary market per container ──────────────────────
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY container_id
            ORDER BY net_arbitrage_gain_usd DESC
        ) AS rn
    FROM arbitrage_candidates
)

-- ── Final output ───────────────────────────────────────────────────────────
SELECT
    event_id,
    container_id,
    event_timestamp,
    commodity,
    tonnage_mt,
    route_name,
    origin,
    destination,
    progress_pct,
    container_lat,
    container_lon,
    temperature_c,
    humidity_pct,
    compressor_status,
    door_open,
    fault_injected,
    is_temp_excursion,
    is_hum_excursion,
    is_vibration_excursion,
    t_ideal_c,
    q10_thermal_multiplier,
    humidity_multiplier,
    degradation_multiplier,
    degraded_shelf_life_hours,
    transit_hours_consumed,
    remaining_shelf_life_hours,
    value_retention_ratio,
    primary_price_usd_per_mt,
    primary_cargo_value_usd,
    secondary_market,
    reroute_distance_km,
    haulage_cost_usd,
    secondary_revenue_usd,
    net_arbitrage_gain_usd,
    reroute_recommended,
    -- Risk tier mirrors Python spoilage_engine.assess_spoilage_risk()
    CASE
        WHEN degradation_multiplier >= 3.0 THEN 'CRITICAL'
        WHEN degradation_multiplier >= 2.0 THEN 'HIGH'
        WHEN degradation_multiplier >= 1.5 THEN 'MEDIUM'
        ELSE 'LOW'
    END                                                      AS spoilage_risk_tier,
    -- Loaded timestamp for incremental freshness checks
    CURRENT_TIMESTAMP()                                      AS dbt_loaded_at
FROM ranked
WHERE rn = 1
