# AtmoSync: Micro-Climate & Cold-Chain Spoilage Arbitrage Analytics
## Final Project & Architecture Report

> **Organization:** Infotact Solutions | **Role:** Data Associate L1 Intern  
> **Author:** Mogal Bushra Kousar (`mogalbushrakousar@gmail.com`)  
> **Branch:** `bushra-dev`

---

## 1. Executive Summary

**AtmoSync** is an end-to-end agro-climatic and cold-chain logistics analytics platform. Extending the Week 1 Crop Suitability Index (CSI) foundation, Weeks 2–4 deliver a complete **Micro-Climate & Spoilage Arbitrage Pipeline** that ingests refrigerated container telemetry, models biological spoilage kinetics using the $Q_{10}$ Arrhenius temperature-respiration law, evaluates secondary-market diversion profitability after haulage costs, materializes analytical marts in Snowflake/dbt Core, dispatches automated Slack/Email operational alerts, and exposes interactive decision views in Streamlit.

---

## 2. End-to-End System Architecture

```text
IoT Fleet Simulator (src/iot_simulator.py)
        │  JSON telemetry (temp, humidity, vibration, GPS, compressor)
        ▼
Partitioned Kafka-Style Broker & DLQ (src/telemetry_stream.py, src/kafka_stream.py)
        │  SHA-256 key partitioning | multi-group offset tracking | DLQ routing
        ▼
Snowflake Cloud DWH (sql/snowflake_schema.sql, sql/snowflake_seed_load.sql, sql/snowflake_optimization.sql)
        │  RAW -> STAGING -> MARTS (clustered incremental tables & materialized views)
        ▼
dbt Core Transformation Layer (dbt/models/staging/, dbt/models/marts/)
        │  stg_container_telemetry -> stg_telemetry_enriched -> fct_spoilage_arbitrage -> fct_spoilage_arbitrage_materialized
        ▼
Spoilage & Arbitrage Engines (src/spoilage_engine.py, src/reroute_optimizer.py)
        │  Q10 degradation multiplier, residual shelf-life, haulage & breakeven distance
        ▼
Downstream Consumers:
  ├── Streamlit UI Tabs (app.py, src/views/telemetry_view.py, src/views/arbitrage_view.py)
  ├── Slack / Email Alert Dispatcher (src/alert_dispatcher.py)
  ├── Compliance Audit CSV/JSON Exporter (src/report_exporter.py)
  └── Scheduled Pipeline & Healthcheck CLI (scripts/run_pipeline.py)
```

---

## 3. Mathematical Models

### 3.1 $Q_{10}$ Thermal Respiration & Humidity Degradation
For a commodity with base shelf life $L_{\text{base}}$, thermal coefficient $Q_{10}$, ideal temperature midpoint $T_{\text{ideal}}$, ideal humidity midpoint $RH_{\text{ideal}}$, and humidity sensitivity $\alpha$:

$$
M_{\text{thermal}} = Q_{10}^{\frac{T_{\text{actual}} - T_{\text{ideal}}}{10}}, \qquad
M_{\text{hum}} = 1 + \alpha \cdot |RH_{\text{actual}} - RH_{\text{ideal}}|
$$

$$
M_{\text{total}} = M_{\text{thermal}} \cdot M_{\text{hum}}, \qquad
L_{\text{remaining}} = \frac{L_{\text{base}}}{M_{\text{total}}}
$$

### 3.2 Spoilage Arbitrage & Breakeven Diversion Distance
Given cargo tonnage $W$ (MT), primary spot price $P_{\text{primary}}$ (USD/MT), salvage floor $f_{\text{salvage}} = 0.05$, secondary price factor $f_{\text{sec}}$, diversion distance $d$ (km), and haulage rate $c$ (USD/MT·km):

$$
\text{Haulage} = d \cdot W \cdot c
$$

$$
\text{Gain}_{\text{arbitrage}} = \left(P_{\text{primary}} \cdot f_{\text{sec}} \cdot W - \text{Haulage}\right) - \left(P_{\text{primary}} \cdot f_{\text{salvage}} \cdot W\right)
$$

$$
d_{\text{breakeven}} = \frac{(f_{\text{sec}} - f_{\text{salvage}}) \cdot P_{\text{primary}}}{c}
$$

---

## 4. Week 2–4 Implementation Inventory

| Week | Module / Artifact | Purpose |
|---|---|---|
| **Week 2** | `src/climate_telemetry.py`, `src/climate_report.py` | Telemetry parsing, z-score anomaly detection, histogram/scatter profiling, Markdown reporting |
| **Week 2** | `src/iot_simulator.py`, `src/telemetry_stream.py` | Deterministic 4-route fleet simulator with fault injection + partitioned broker & DLQ |
| **Week 2** | `sql/snowflake_schema.sql`, `sql/snowflake_seed_load.sql`, `src/warehouse_loader.py` | Snowflake RAW/STAGING/MARTS DDL, RBAC roles, `COPY INTO` seed scripts, CSV seeds |
| **Week 2** | `dbt/models/staging/*`, `dbt/tests/*`, `scripts/validate_mid_project.py` | dbt staging SQL models, singular integrity tests, mid-project validator |
| **Week 2** | `src/views/telemetry_view.py`, `app.py` | Streamlit `🚢 Container Telemetry` baseline dashboard tab |
| **Week 3** | `src/spoilage_engine.py`, `src/reroute_optimizer.py` | $Q_{10}$ spoilage kinetics engine + secondary-market reroute optimizer |
| **Week 3** | `dbt/models/marts/fct_spoilage_arbitrage.sql`, `dbt/models/marts/schema.yml` | dbt Spoilage Arbitrage fact mart & column contract tests |
| **Week 3** | `src/kafka_stream.py`, `src/views/arbitrage_view.py`, `notebooks/03_container_climate_arbitrage.ipynb` | Multi-group consumer lag monitor, `🔴 Spoilage Arbitrage` UI tab, Week 3 EDA notebook |
| **Week 3** | `tests/test_integration_pipeline.py` | End-to-end integration test suite |
| **Week 4** | `dbt/models/marts/fct_spoilage_arbitrage_materialized.sql`, `sql/snowflake_optimization.sql` | Snowflake micro-partition clustering keys, incremental merge mart, materialized views |
| **Week 4** | `src/alert_dispatcher.py`, `scripts/run_pipeline.py`, `src/report_exporter.py` | Slack/Email webhook alerts with cooldown, scheduled pipeline CLI, CSV/JSON audit export |
| **Week 4** | `scripts/evaluate_arbitrage_model.py`, `reports/model_evaluation_summary.md` | Multi-seed model evaluation & sensitivity benchmark |

---

## 5. Observed Evaluation Results

From `reports/model_evaluation_summary.md` (run via `scripts/evaluate_arbitrage_model.py` across seeds `101`, `2026`, `4096` with `steps=24`):

- **Multi-Seed Fleet Arbitrage:** 96 events/run, 0 rejected records, 4/4 containers evaluated, 4/4 reroutes recommended, **$152,583.80** total arbitrage gain per run, average remaining shelf-life **140.99–141.56 h**.
- **Streaming Throughput & Lag SLA:** 96 events published across 4 partitions, max final consumer lag `0` (SLA threshold `0`), measured throughput **12,856.3 events/sec** (`22.4` ms).
- **Commodity $Q_{10}$ Sensitivity (+10 °C excursion):**
  - Strawberry ($Q_{10}=2.50$): `96.0 h` → `38.4 h`
  - Tomato ($Q_{10}=2.15$): `144.0 h` → `67.0 h`
  - Avocado ($Q_{10}=2.20$): `168.0 h` → `76.4 h`
  - Mango ($Q_{10}=2.10$): `192.0 h` → `91.4 h`
  - Banana ($Q_{10}=2.00$): `240.0 h` → `120.0 h`

---

## 6. Operational Runbook

```powershell
# 1. Pipeline healthcheck (artifact + Kafka lag SLA verification)
python scripts/run_pipeline.py --healthcheck

# 2. Run scheduled end-to-end cycle & emit JSON summary
python scripts/run_pipeline.py --steps 24 --seed 2026 --output-dir reports/runs

# 3. Generate multi-seed model evaluation report
python scripts/evaluate_arbitrage_model.py

# 4. Launch Streamlit dashboard
streamlit run app.py
```
