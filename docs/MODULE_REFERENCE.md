# AtmoSync — Module Reference & Usage Guide

> Complete developer and viva reference for all **19 backend analytics modules** in `src/` and their mapping across the three role workspaces.

---

## Role-to-Module Architecture Map

| Role Workspace | Primary UI View | Core Backend Modules |
|---|---|---|
| **Commodities Trader** | `src/views/cold_chain_view.py` | `iot_simulator`, `spoilage_arbitrage`, `tax_fuel_optimizer`, `monte_carlo_risk`, `alerts` |
| **Agronomist** | `src/views/agro_view.py` | `arbitrage`, `economics`, `ml_forecaster`, `data_loader` |
| **Supply Chain Analyst** | `src/views/supply_chain_view.py` | `geofencing`, `sensor_calibration`, `kafka_pipeline`, `websocket_gateway`, `profiler`, `data_quality`, `esg_sustainability`, `reports`, `audit_logger` |
| **Shared Auth & Registry** | `src/views/auth_view.py` | `auth`, `__init__` |

---

## 1. Commodities Trader Modules (Financial & Risk)

### `iot_simulator.py`
Simulates container micro-climate telemetry (temperature, humidity, vibration, GPS, tonnage, cargo value).
- `generate_fleet_telemetry(num_containers: int = 8, inject_anomalies: bool = True) -> pd.DataFrame`

```python
from iot_simulator import generate_fleet_telemetry
fleet_df = generate_fleet_telemetry(num_containers=8)
```

### `spoilage_arbitrage.py`
Arrhenius $Q_{10}$ spoilage rate kinetics and primary-vs-secondary market reroute calculations.
- `calculate_spoilage_rate_multiplier(commodity: str, internal_temp_c: float, internal_hum: float) -> float`
- `evaluate_container_arbitrage(container_row: pd.Series) -> Dict`
- `compute_fleet_arbitrage_summary(telemetry_df: pd.DataFrame) -> pd.DataFrame`

```python
from spoilage_arbitrage import calculate_spoilage_rate_multiplier, compute_fleet_arbitrage_summary
mult = calculate_spoilage_rate_multiplier("Hass Avocados", internal_temp_c=17.0, internal_hum=85.0)
summary_df = compute_fleet_arbitrage_summary(fleet_df)
```

### `tax_fuel_optimizer.py`
Calculates diesel surcharges, highway tolls, state APMC mandi fees, and carbon levies for rerouted trips.
- `compute_fiscal_arbitrage_breakdown(container_id, target_market, target_state, distance_km, gross_salvage_usd, fuel_surcharge_multiplier=1.0) -> NetArbitrageFiscalBreakdown`

```python
from tax_fuel_optimizer import compute_fiscal_arbitrage_breakdown
fiscal = compute_fiscal_arbitrage_breakdown("CONT-1000", "Pune Mandi", "Maharashtra", 140.0, 28000.0)
print(fiscal.net_realized_arbitrage_usd, fiscal.margin_retention_pct)
```

### `monte_carlo_risk.py`
Stochastic Monte Carlo simulator estimating expected loss, 95%/99% Value-at-Risk (VaR), and pre-cooling targets.
- `simulate_spoilage_var(config: MonteCarloConfig) -> RiskSimulationResult`
- `simulate_fleet_var(fleet_df: pd.DataFrame, n_simulations: int = 500, seed: int = 42) -> Dict[str, Any]`

```python
from monte_carlo_risk import MonteCarloConfig, simulate_spoilage_var
res = simulate_spoilage_var(MonteCarloConfig(commodity="Hass Avocados", cargo_value_usd=45000.0, transit_hours=48.0))
```

### `alerts.py`
Formats Slack Block Kit payloads and email notifications, dispatching and logging alerts to `data/alert_history.json`.
- `format_slack_block_kit_payload(container_data: Dict, evaluation_data: Dict) -> Dict`
- `format_email_alert_payload(container_data: Dict, evaluation_data: Dict, recipient: str = "trader@infotact.in") -> Dict`
- `dispatch_arbitrage_alert(container_data: Dict, evaluation_data: Dict, channel: str = "all") -> Dict`
- `get_alert_history(limit: int = 10) -> List[Dict]`

---

## 2. Agronomist Modules (Crop Science & Yield)

### `arbitrage.py`
Computes Crop Suitability Index (0–100), Haversine hub distances, and regional statistical tests.
- `band_score(x, lo, hi, tol) -> np.ndarray`
- `calculate_crop_suitability(df: pd.DataFrame, crop: str) -> pd.Series`
- `haversine_distance(lat1, lon1, lat2, lon2) -> float`
- `find_microclimate_arbitrage(aggregated_loc_df, origin_location, max_radius_km=500.0) -> Tuple[Optional[pd.Series], pd.DataFrame]`
- `run_location_ttest(df, loc_a, loc_b) -> Dict[str, float]`
- `run_regional_anova(df, group_col="region") -> Dict[str, float]`

### `economics.py`
Estimates farm yield gains (quintals/ha), INR revenue, haulage cost, and breakeven distance using MSP benchmarks.
- `calculate_crop_economic_arbitrage(crop, baseline_csi, target_csi, farm_size_hectares=5.0, transport_distance_km=120.0) -> Dict`
- `compute_location_economic_rankings(loc_df, crop, base_loc_name, farm_size_ha=5.0) -> pd.DataFrame`

### `ml_forecaster.py`
Trains scikit-learn Random Forest regressors to predict CSI and yield loss under +1.5°C, +2.0°C, and +3.0°C warming scenarios.
- `train_models() -> Tuple[Dict, List[ModelReport]]`
- `run_scenario_forecast(models: Dict, commodity: str, features: ClimateFeatures) -> List[ForecastResult]`
- `bulk_forecast(models: Dict, features: ClimateFeatures) -> Dict[str, List[ForecastResult]]`

### `data_loader.py`
Handles dataset discovery, fallback loading, structural inspection, and data dictionary generation.
- `find_dataset_path(preferred_path="data/raw/GlobalWeatherRepository.csv") -> Tuple[str, bool]`
- `load_dataset(file_path=None) -> Tuple[pd.DataFrame, bool]`
- `inspect_dataset_structure(df: pd.DataFrame) -> Dict`
- `generate_data_dictionary(df: pd.DataFrame) -> pd.DataFrame`

---

## 3. Supply Chain & Pipeline Modules (Operations & Governance)

### `geofencing.py`
Audits GPS coordinates against Golden Quadrilateral freight corridors using cross-track distance.
- `compute_cross_track_distance(lat: float, lon: float, corridor_waypoints: List[Tuple[float, float]]) -> float`
- `evaluate_container_geofence(container_id, lat, lon, corridor_name="NH44_NORTH_SOUTH") -> GeofenceStatus`
- `audit_fleet_geofencing(fleet_df: pd.DataFrame) -> Tuple[List[GeofenceStatus], Dict[str, Any]]`

### `sensor_calibration.py`
Filters road vibration noise (> 1.2g) and compensates temperature sensor drift before downstream alerts run.
- `filter_vibration_noise(raw_temp: float, vibration_g: float) -> Tuple[float, bool]`
- `detect_sensor_drift(calibrated_temp: float, historical_baseline_temp: float) -> Tuple[float, bool]`
- `calibrate_container_packet(row: pd.Series) -> CalibratedReading`
- `calibrate_fleet_telemetry(fleet_df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]`

### `kafka_pipeline.py` & `websocket_gateway.py`
Simulates high-throughput IoT ingestion into Snowflake and multiplexed WebSocket event channels.
- `run_pipeline_benchmark(events_to_stream: int = 500) -> Dict`
- `WebSocketGateway` (`WSClientSession`, `WSMessage`) for channel subscription, heartbeat checks, and fanout.

### `data_quality.py` & `profiler.py`
Enforces packet schema contracts, quarantines invalid telemetry, and benchmarks SLA execution latency (< 10ms).
- `validate_telemetry_packet(payload: Dict[str, Any]) -> PacketValidationResult`
- `audit_dataset_quality(df: pd.DataFrame) -> FleetQualityScorecard`
- `audit_pipeline_sla_benchmarks(num_runs: int = 50) -> Dict[str, Any]`
- `timed_execution(sla_threshold_ms: float = 100.0, operation_name: str = None)`

### `esg_sustainability.py` & `reports.py`
Computes avoided food waste (tonnes), net $\text{CO}_2\text{e}$ abatement, ESG ratings, fleet CSV exports, and SHA-256 signed audit reports.
- `compute_container_esg(row: pd.Series) -> ContainerESGMetrics`
- `compute_fleet_esg_summary(fleet_df: pd.DataFrame) -> FleetESGSummary`
- `generate_esg_executive_report(summary: FleetESGSummary) -> str`
- `generate_fleet_csv(fleet_df: pd.DataFrame) -> str`
- `generate_audit_report(fleet_df: pd.DataFrame, auditor_name: str = ...) -> Dict[str, Any]`

---

## 4. Security & Authentication Modules

### `auth.py` & `audit_logger.py`
Manages SHA-256 password hashing, persona accounts, RBAC authorization checks, and tamper-evident chained logging.
- `authenticate_user(email: str, password: str) -> Tuple[bool, Optional[Dict], str]`
- `register_user(name, email, password, role="Agronomist", organization="...") -> Tuple[bool, str]`
- `get_demo_accounts() -> Dict[str, Dict]`
- `authorize_action(user_email, user_role, action, resource_id, required_role) -> bool`
