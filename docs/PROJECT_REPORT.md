# AtmoSync — Project Completion Report

**Project Title:** AtmoSync: Micro-Climate Monitoring & Spoilage Arbitrage Analytics Platform  
**Organization:** Infotact Solutions  
**Team Members:** Jahnavi Talluru (Lead), Sasi, Bushra  
**Date:** December 2026

---

## 1. Executive Summary
**AtmoSync** is a role-based decision intelligence platform designed to prevent perishable agricultural post-harvest spoilage and optimize regional crop sourcing decisions. Rather than treating weather and transit monitoring as passive reporting, the platform transforms real-time container micro-climate telemetry into actionable financial, agronomic, and operational recommendations across three strictly separated workspaces.

---

## 2. Problem Statement & Objectives
1. **Cold-Chain Thermal Spoilage:** Minor refrigeration failures or road delays accelerate biological decay exponentially; monitoring temperature without market context fails to trigger timely cargo rerouting.
2. **Crop Sourcing Blind Spots:** Farmers and agronomists lack localized suitability benchmarks connecting multi-variable micro-climate weather data directly to MSP pricing and net haulage ROI.
3. **Sensor Noise & Governance Gaps:** Uncalibrated IoT sensors generate vibration-induced false alarms, while multi-stakeholder portals require strict Role-Based Access Control (RBAC) and auditable data contracts.

---

## 3. System Architecture & Role Differentiation

| Layer | Implementation |
|---|---|
| **Ingestion & Simulation** | `iot_simulator.py`, `websocket_gateway.py`, `kafka_pipeline.py` (event streaming & consumer lag simulation) |
| **Storage & ELT Models** | `sql/snowflake_schema.sql` (Snowflake DDL & RBAC roles) and `dbt/` models (`stg_container_telemetry`, `fct_spoilage_arbitrage`) |
| **Core Analytical Engines** | 19 modular Python packages covering $Q_{10}$ decay, CSI scoring, Random Forest forecasting, Monte Carlo VaR, fiscal deductions, geofencing, sensor calibration, data contracts, ESG, and audit logging |
| **Presentation & RBAC** | `app.py` + `src/views/` enforcing zero overlapping tabs and distinct themes across 3 personas |

### Three Unique Role Workspaces
- **💼 Commodities Trader (`cold_chain_view.py`)** — Red/Amber financial desk: Live Arbitrage & Reroute decision table with commodity/status filters, $Q_{10}$ shelf-life decay simulator, diesel/toll/APMC net profit breakdown, 1,000-trip Monte Carlo VaR risk simulation, Slack/Email webhook alerts, and CSV exports.
- **🌾 Agronomist (`agro_view.py`)** — Emerald Green climate lab: Regional Crop Suitability Index (0–100) rankings with CSV exports, interactive suitability scatter map, Haversine nearby-hub finder, INR farm yield & breakeven ROI estimator, Kharif/Rabi/Zaid trends with date-range filtering, and cached Random Forest warming forecasts.
- **🚚 Supply Chain Analyst (`supply_chain_view.py`)** — Royal Blue operations monitor: Golden Quadrilateral 35 km GPS geofencing with corridor/status filters, IoT vibration damping & drift calibration, Kafka throughput & <10 ms SLA latency benchmarking, dead-letter queue validation, ESG $\text{CO}_2\text{e}$ credits, and SHA-256 tamper-evident audit exports.

---

## 4. Verification & Results
- **Pre-Flight Environment Healthcheck:** `python scripts/healthcheck.py` passes runtime, directory layout, all 19 module imports, and $Q_{10}$ kinetics math checks (`Status: HEALTHY`).
- **Automated Test Suite:** 20 unit and integration test suites totaling **115 passing tests** validating analytical formulas, edge cases, RBAC boundaries, end-to-end exports, and dependency hygiene.
- **Containerization & CI:** Multi-stage `Dockerfile`, `docker-compose.yml`, `.streamlit/config.toml`, and GitHub Actions CI matrix across Python 3.11, 3.12, and 3.13.

---

## 5. Limitations & Future Scope
- **Simulated Telemetry:** IoT feeds, Kafka broker throughput benchmarks, and market prices in this repository are deterministically simulated for offline reproducibility and academic evaluation.
- **Future Enhancements:**
  1. Connect live MQTT / Apache Kafka brokers and real-time APMC Agmarknet pricing APIs.
  2. Integrate satellite NDVI soil moisture feeds into the Agronomist CSI scoring model.
  3. Deploy PostgreSQL or Snowflake-backed user and alert storage for multi-node cloud hosting.
