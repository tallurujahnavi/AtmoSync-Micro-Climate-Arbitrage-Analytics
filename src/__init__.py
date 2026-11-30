"""
AtmoSync: Micro-Climate Monitoring & Spoilage Arbitrage Analytics
=================================================================

A role-based Streamlit application for real-time perishable commodity
cold-chain monitoring, spoilage arbitrage decision-making, crop suitability
analysis, and supply-chain operations management.

Modules
-------
iot_simulator        : Simulates IoT container telemetry (temp, humidity, GPS, vibration).
spoilage_arbitrage   : Q10 spoilage decay model and reroute arbitrage decision engine.
arbitrage            : Crop Suitability Index (CSI) calculation and spatial analysis.
economics            : Farm yield, MSP pricing, and haulage breakeven calculations.
ml_forecaster        : Random Forest climate-warming CSI & yield-loss predictor.
monte_carlo_risk     : Stochastic Monte Carlo spoilage VaR (Value-at-Risk) simulator.
tax_fuel_optimizer   : Diesel, highway toll, APMC mandi cess, and carbon levy calculator.
alerts               : Slack and email webhook alert engine with alert history log.
sensor_calibration   : Vibration damping, temperature drift correction, false-positive filter.
geofencing           : Freight corridor assignment and cross-track deviation monitor.
kafka_pipeline       : Kafka streaming event simulator and consumer lag benchmark.
websocket_gateway    : WebSocket channel multiplexer and heartbeat monitor.
data_quality         : Schema contract validator and dead-letter queue for bad telemetry.
profiler             : Execution latency benchmarking and pipeline SLA compliance auditor.
esg_sustainability   : Carbon emissions abatement and food-waste avoidance analytics.
reports              : Fleet CSV export and SHA-256 tamper-evident audit report generator.
audit_logger         : Cryptographically chained audit ledger with RBAC enforcement.
auth                 : Role-based user authentication and demo account management.
data_loader          : CSV/dataset loading, cleaning, and structural inspection utilities.

Views
-----
views.auth_view          : Login and registration portal with one-click demo access.
views.cold_chain_view    : Commodities Trader dashboard (spoilage, reroute, risk, alerts).
views.agro_view          : Agronomist dashboard (CSI rankings, maps, yield, ML forecast).
views.supply_chain_view  : Supply Chain Analyst dashboard (GPS, IoT, pipeline, ESG, reports).

Authors
-------
Jahnavi Talluru (Lead), Sasi, Bushra — Infotact Internship, Nov–Dec 2026.
"""

__version__ = "1.0.0"
__author__ = "Jahnavi Talluru, Sasi, Bushra"
__project__ = "AtmoSync: Micro-Climate Monitoring & Spoilage Arbitrage Analytics"

# Module registry for programmatic access and healthcheck validation
MODULE_REGISTRY = [
    "iot_simulator",
    "spoilage_arbitrage",
    "arbitrage",
    "economics",
    "ml_forecaster",
    "monte_carlo_risk",
    "tax_fuel_optimizer",
    "alerts",
    "sensor_calibration",
    "geofencing",
    "kafka_pipeline",
    "websocket_gateway",
    "data_quality",
    "profiler",
    "esg_sustainability",
    "reports",
    "audit_logger",
    "auth",
    "data_loader",
]
