# AtmoSync — Model & Spoilage Arbitrage Evaluation Summary

> **Generated (UTC):** `2026-12-07T16:13:12.423767+00:00`  
> **Scope:** $Q_{10}$ Thermal Spoilage Kinetics, Reroute Arbitrage Financial Model, and Partitioned Stream Throughput

## 1. Multi-Seed Fleet Arbitrage Evaluation

| Seed | Events | Rejected | Containers | Reroutes Recommended | Total Arbitrage Gain (USD) | Avg Remaining Shelf-Life (h) |
|---:|---:|---:|---:|---:|---:|---:|
| 101 | 96 | 0 | 4 | 4 | $152,583.80 | 141.46 |
| 2026 | 96 | 0 | 4 | 4 | $152,583.80 | 140.99 |
| 4096 | 96 | 0 | 4 | 4 | $152,583.80 | 141.56 |

## 2. Streaming Throughput & Consumer Lag SLA

- **Events Published:** `96` across `4` partitions
- **Max Final Consumer Lag:** `0` (SLA threshold: `0`)
- **All Consumer Groups Within SLA:** `True`
- **Measured Throughput:** `12856.3` events/sec (`22.4` ms)

## 3. Commodity $Q_{10}$ Thermal Sensitivity

| Commodity | $Q_{10}$ Factor | Base Shelf-Life (h) | +5 °C Excursion (h) | +10 °C Excursion (h) |
|---|---:|---:|---:|---:|
| Avocado | 2.20 | 168.0 | 113.3 | 76.4 |
| Banana | 2.00 | 240.0 | 169.7 | 120.0 |
| Mango | 2.10 | 192.0 | 132.5 | 91.4 |
| Strawberry | 2.50 | 96.0 | 60.7 | 38.4 |
| Tomato | 2.15 | 144.0 | 98.2 | 67.0 |
