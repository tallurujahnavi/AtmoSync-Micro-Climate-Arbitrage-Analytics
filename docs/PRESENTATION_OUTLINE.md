# AtmoSync: Presentation Outline & Demo Script

> **Organization:** Infotact Solutions | **Role:** Data Associate L1 Intern  
> **Presenter:** Mogal Bushra Kousar | **Branch:** `bushra-dev`

---

## Slide-by-Slide Deck Outline (10 Slides)

1. **Title & Problem Statement**
   - *AtmoSync: Micro-Climate & Cold-Chain Spoilage Arbitrage Analytics*
   - Why agricultural perishables (Strawberry, Avocado, Mango, Tomato, Banana) suffer severe post-harvest losses during thermal excursions.
2. **Project Evolution (Weeks 1–4)**
   - Week 1: Crop Suitability Index (CSI) & spatial growing-condition arbitrage
   - Week 2: IoT container telemetry simulator, Kafka-style streaming, Snowflake DWH & dbt staging
   - Week 3: $Q_{10}$ Arrhenius spoilage kinetics, reroute arbitrage optimizer, dbt marts, Streamlit UI
   - Week 4: Snowflake clustering/materialized views, Slack/Email alerts, orchestration, audit export & evaluation
3. **End-to-End Data & Streaming Architecture**
   - `IoTSimulator` → `InMemoryKafkaBroker` (4 partitions + DLQ) → Snowflake `RAW`/`STAGING`/`MARTS` → dbt Core → Streamlit & Webhook Alerts
4. **Telemetry Profiling & Fault Injection**
   - 4 shipping corridors, compressor drift, humidity spike, and vibration shock fault modes (`src/iot_simulator.py`, `src/climate_telemetry.py`).
5. **Cloud Warehouse & dbt Core Lineage**
   - `stg_container_telemetry` + `stg_commodity_pricing` → `stg_telemetry_enriched` → `fct_spoilage_arbitrage` → `fct_spoilage_arbitrage_materialized`.
   - Micro-partition `CLUSTER BY (commodity, spoilage_risk_tier, TO_DATE(event_timestamp))` and `MV_ACTIVE_REROUTE_OPPORTUNITIES`.
6. **$Q_{10}$ Thermal Respiration & Spoilage Kinetics**
   - Exponential shelf-life decay $Q_{10}^{(T - T_{\text{ideal}})/10}$ combined with humidity deviation penalty $\alpha$.
   - +10 °C excursion halves or worse shelf life (e.g., Strawberry `96.0 h` → `38.4 h`).
7. **Spoilage Arbitrage & Reroute Financial Model**
   - Haulage cost, 5% primary salvage floor, breakeven diversion radius, and net arbitrage gain ranking.
8. **Operational Automation & Compliance**
   - `AlertDispatcher` (Slack Block Kit + Email + cooldown deduplication), `scripts/run_pipeline.py` healthcheck CLI, and CSV/JSON audit export (`src/report_exporter.py`).
9. **Observed Evaluation & Test Results**
   - Multi-seed benchmark: 96 events/run, 0 DLQ rejections, **$152,583.80** arbitrage gain across 4 containers, **12,856.3 events/sec** with `0` consumer lag.
   - **90 unit & integration tests passing** across 20 stdlib `unittest` modules covering ingestion, dbt SQL contracts, spoilage kinetics, arbitrage, alerts, and UI data bundles.
10. **Live Demo & Future Roadmap**
    - Real-time Kafka Connect / Snowpipe integration, live GPS telematics feeds, and dynamic spot-market API pricing.

---

## Live Demo Script (5 Minutes)

1. **Healthcheck & Orchestrated Run (1 min):**
   ```powershell
   python scripts/run_pipeline.py --healthcheck
   python scripts/run_pipeline.py --steps 24 --seed 2026 --output-dir reports/runs
   ```
2. **Multi-Seed Evaluation Benchmark (1 min):**
   ```powershell
   python scripts/evaluate_arbitrage_model.py
   ```
   Show `reports/model_evaluation_summary.md`.
3. **Interactive Streamlit Dashboard (2 min):**
   ```powershell
   streamlit run app.py
   ```
   - Open `🚢 Container Telemetry` tab: inspect corridor positions, temperature/humidity distributions, and excursion matrix.
   - Open `🔴 Spoilage Arbitrage` tab: highlight at-risk containers, net arbitrage gain chart, and shelf-life countdown bars.
4. **Automated Test Verification (1 min):**
   Run the `unittest` suite to demonstrate zero-dependency reproducibility.
