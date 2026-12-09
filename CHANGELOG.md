# Changelog — AtmoSync: Micro-Climate Arbitrage Analytics

All notable milestones across the AtmoSync project are documented in this file.

## [1.0.2] — 2026-12-09 (Final Release)
### Polished & Finalized
- **Synchronized Supply Chain Map & Table Filtering** (`supply_chain_view.py`): Connected Assigned Corridor and Route Status filters directly to the interactive container GPS map in addition to the compliance table.
- **Organization Metadata Cleanup** (`auth.py`): Replaced legacy academic default strings with consistent AtmoSync labels across persona profiles and user registration.
- **Final Documentation & CI Alignment**: Updated architecture specifications (`FINAL_SYSTEM_ARCHITECTURE.md`), added `v1.0.2` sidebar release tag (`app.py`), and verified **115 passing tests** across all 20 suites.

## [1.0.1] — 2026-12-08
### Fixed & Verified (Full Test Discovery)
- **Full `unittest` Discovery Across All 20 Suites (`114 Tests`)**: Migrated 6 standalone test modules (`test_alerts.py`, `test_arbitrage.py`, `test_auth.py`, `test_economics.py`, `test_kafka_pipeline.py`, `test_spoilage_arbitrage.py`) to `unittest.TestCase` classes so `python -m unittest discover` and GitHub Actions CI run every single suite instead of skipping function-only files.
- **Test Isolation**: Mocked `ALERT_LOG_FILE` and `USER_DATA_FILE` with temporary directories in `test_alerts.py` and `test_auth.py` so running tests never mutates tracked JSON data files.
- **Healthcheck & Exports**: Synced `scripts/healthcheck.py` with all 19 modules in `MODULE_REGISTRY` and added profit/alert CSV downloads across Agronomist and Trader views.

## [1.0.0] — 2026-12-06
### Added & Polished (Week 4)
- **Role-Exclusive Sidebar Themes & Quick-Pulse Widgets** (`app.py`): Amber/gold financial desk pulse for Commodities Traders, emerald green crop/season summary for Agronomists, and royal blue RBAC audit pulse for Supply Chain Analysts.
- **Persona-Specific CSV Exports & Filters**: Added arbitrage & fleet CSV downloads and commodity/decision filters for Traders (`cold_chain_view.py`), CSI ranking CSV exports and season/date-range filters for Agronomists (`agro_view.py`), and freight corridor/compliance filters plus live RBAC event logs for Supply Chain Analysts (`supply_chain_view.py`, `audit_logger.py`).
- **Performance & Deployment Hygiene**: Cached Random Forest climate models with `@st.cache_resource`, migrated all UI widgets off deprecated `use_container_width` calls to `width="stretch"`, streamlined `requirements.txt`, and added `.streamlit/config.toml`.
- **Documentation & Testing**: Added `docs/MODULE_REFERENCE.md`, `docs/VIVA_QA.md`, `docs/PROJECT_REPORT.md`, and `tests/test_integration_pipeline.py`, expanding automated test coverage to **86 passing tests**.

## [0.3.0] — 2026-11-29
### Added (Week 3)
- Distinct red/amber, green, and blue visual themes across all three role dashboards and a clean native Streamlit two-column login portal (`auth_view.py`).
- Monte Carlo spoilage Value-at-Risk engine (`monte_carlo_risk.py`), Indian diesel/toll/APMC fee optimizer (`tax_fuel_optimizer.py`), and ESG carbon abatement analytics (`esg_sustainability.py`).
- Sensor drift/vibration calibration (`sensor_calibration.py`), highway corridor geofencing (`geofencing.py`), data quality dead-letter queue (`data_quality.py`), SLA profiler (`profiler.py`), WebSocket gateway (`websocket_gateway.py`), and hash-chained RBAC audit ledger (`audit_logger.py`).
- Multi-stage `Dockerfile`, `docker-compose.yml`, GitHub Actions CI, and `scripts/healthcheck.py`.

## [0.2.0] — 2026-11-22
### Added (Week 2)
- Role-based authentication (`auth.py`) and strictly separated dashboards for Commodities Trader, Agronomist, and Supply Chain Analyst.
- $Q_{10}$ spoilage arbitrage engine (`spoilage_arbitrage.py`), IoT fleet simulator (`iot_simulator.py`), Kafka pipeline benchmark (`kafka_pipeline.py`), Snowflake DDL (`sql/snowflake_schema.sql`), dbt models (`dbt/`), INR farm economics (`economics.py`), and Slack/Email alerts (`alerts.py`).

## [0.1.0] — 2026-11-18
### Added (Week 1–2 Kickoff)
- Initial repository setup, exploratory weather analysis notebooks (`notebooks/`), and core Crop Suitability Index (CSI) & Haversine hub calculation (`arbitrage.py`, `data_loader.py`).
