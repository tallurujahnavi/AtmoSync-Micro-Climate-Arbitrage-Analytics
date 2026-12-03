# AtmoSync — Viva & Project Presentation Q&A Guide

> Quick reference for final project demonstration and oral viva defense across all three role workspaces.

---

## 1. Project Overview & Problem Statement

**Q: What problem does AtmoSync solve?**  
Perishable agricultural produce spoils rapidly when cold-chain refrigeration drifts above optimal temperatures during long highway hauls. Traditional systems monitor temperature passively and report losses *after* delivery. AtmoSync combines micro-climate telemetry with market economics to compute **Spoilage Arbitrage**—detecting early thermal excursions, calculating remaining shelf life in real time, and recommending profitable early diversion to a nearby secondary wholesale market (mandi) before the cargo spoils completely.

**Q: Why are there three separate roles in AtmoSync?**  
Each stakeholder makes different decisions from climate and logistics data:
1. **Commodities Trader** focuses on **financial arbitrage & risk** (reroute P&L, shelf-life curves, diesel/toll/APMC fee deductions, Monte Carlo Value-at-Risk, Slack/Email alerts).
2. **Agronomist** focuses on **land & crop science** (Crop Suitability Index 0–100, regional suitability maps, nearby hub comparison, farm yield/profit in INR, Random Forest climate warming forecasts).
3. **Supply Chain Analyst** focuses on **operations & data reliability** (Golden Quadrilateral GPS geofencing, IoT vibration/drift calibration, Kafka-Snowflake-dbt pipeline benchmarks, data quality quarantine, ESG CO₂ impact, RBAC audit logs).

Role-Based Access Control (`app.py` + `audit_logger.py`) keeps every workspace cleanly isolated with zero overlapping analytical tabs.

---

## 2. Core Algorithms & Mathematical Models

**Q: How does the Spoilage Arbitrage temperature formula work?**  
We model biological respiration using an Arrhenius-inspired **$Q_{10}$ thermal degradation factor** in `src/spoilage_arbitrage.py`:
- Within ideal storage range, rate multiplier = `1.0`.
- Above ideal maximum temperature: `temp_factor = q10 ** ((T - T_ideal_max) / 10.0)`.
- Humidity deviations (too dry or overly humid) add a dehydration/mold penalty (`hum_factor`).
- Effective remaining shelf life = `base_shelf_life_hours / multiplier`.
- If `hours_remaining_shelf_life < hours_to_primary_market`, the primary shipment faces severe spoilage loss; diverting to a closer secondary mandi captures net positive arbitrage gain after deducting refrigerated haulage cost (`$0.08 / ton-km`).

**Q: How is Crop Suitability Index (CSI) calculated?**  
In `src/arbitrage.py`, each weather observation is scored smoothly from `0` to `100` using a trapezoidal `band_score()` across four agronomic variables—temperature, humidity, rainfall, and UV index—weighted per crop (`Rice`, `Wheat`, `Cotton`, `Maize`, `Groundnut`, `Sugarcane`). Comparing a target city against the regional average or current hub identifies micro-climate arbitrage opportunities via Haversine distance.

**Q: What does the Monte Carlo simulator measure?**  
In `src/monte_carlo_risk.py`, vectorized NumPy runs `N` stochastic transit simulations (default 1,000 trips) incorporating ambient temperature variance and random heatwave spikes. It outputs spoilage probability (%), expected dollar loss, **95% and 99% Value-at-Risk (VaR)**, and recommended pre-cooling hours.

**Q: How are IoT sensor false alarms prevented?**  
In `src/sensor_calibration.py`, road vibration spikes (`> 1.2g`) are damped and persistent thermal drift (`> 1.5°C` deviation from setpoint baseline) is separated from true cooling failures before triggering trader alerts. Invalid out-of-range packets are quarantined by `src/data_quality.py`.

**Q: How does the Random Forest ML model work?**  
In `src/ml_forecaster.py`, a `RandomForestRegressor` (scikit-learn) predicts Crop Suitability Index and yield loss under `+1.5°C`, `+2.0°C`, and `+3.0°C` warming scenarios using ambient temperature, humidity, post-harvest transit hours, and pre-cooling status, reporting test-split `MAE` and `R²`.

---

## 3. Data Engineering, Security & Validation

**Q: Is the Kafka / Snowflake / IoT telemetry live hardware or simulated?**  
All IoT telemetry, Kafka event streams, Slack/Email webhooks, and market prices are **deterministically simulated** in Python (`iot_simulator.py`, `kafka_pipeline.py`, `alerts.py`) for academic evaluation. Snowflake warehouse schemas (`sql/`) and dbt transformation models (`dbt/`) define the target production cloud data pipeline.

**Q: How is role security enforced and audited?**  
User credentials in `src/auth.py` use SHA-256 hashing, `app.py` restricts views via `ROLE_WORKSPACE_MAP`, and `src/audit_logger.py` records authorization decisions in a **cryptographically hash-chained ledger** so any post-write tampering breaks chain verification.

**Q: How is the application tested and validated?**  
- Pre-flight check: `python scripts/healthcheck.py` verifies Python runtime, folder layout, module imports, and spoilage kinetics math sanity.
- Automated suite: `python -m unittest discover -s tests -p "test_*.py"` executes **80+ unit and integration tests** covering all 19 modules, RBAC isolation, end-to-end pipelines, and edge cases.
- CI pipeline: `.github/workflows/ci.yml` + multi-stage `Dockerfile` + `docker-compose.yml`.

---

## 4. Team Contribution Summary

| Member | Key Modules & Ownership |
|---|---|
| **Jahnavi Talluru (Lead)** | Overall architecture, `app.py` RBAC, login & role views, spoilage arbitrage, Kafka pipeline, Monte Carlo risk, DevOps/CI, tests & documentation |
| **Sasi** | Agronomic CSI engine (`arbitrage.py`), farm economics (`economics.py`), APMC/fuel optimizer (`tax_fuel_optimizer.py`), ML forecaster (`ml_forecaster.py`), ESG analytics (`esg_sustainability.py`) |
| **Bushra** | Sensor calibration (`sensor_calibration.py`), freight geofencing (`geofencing.py`), Slack/Email alerts (`alerts.py`), CSV & audit reports (`reports.py`), data quality (`data_quality.py`) |
