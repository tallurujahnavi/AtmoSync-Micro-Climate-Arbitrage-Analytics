"""
Week 3 Day 7 — End-to-End Integration Tests
Exercises the full AtmoSync pipeline:
  IoT Simulator -> Kafka Stream & DLQ -> Telemetry Cleaning ->
  Q10 Spoilage Kinetics -> Reroute Arbitrage -> Dashboard Data Bundles
"""

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.climate_report import generate_container_climate_matrix
from src.climate_telemetry import summarize_by_container
from src.iot_simulator import IoTSimulator, default_fleet_configs
from src.kafka_stream import (
    DEFAULT_DLQ_TOPIC,
    DEFAULT_TELEMETRY_TOPIC,
    InMemoryKafkaBroker,
    KafkaStreamMonitor,
    TelemetryConsumer,
    TelemetryProducer,
)
from src.reroute_optimizer import build_fleet_arbitrage_report
from src.spoilage_engine import compute_fleet_spoilage
from src.views.arbitrage_view import prepare_spoilage_arbitrage_dashboard_data
from src.views.telemetry_view import prepare_container_telemetry_dashboard_data
from src.warehouse_loader import load_commodity_pricing


class TestEndToEndIntegrationPipeline(unittest.TestCase):
    def test_simulator_to_kafka_spoilage_and_arbitrage_pipeline(self) -> None:
        # 1. Simulate fleet telemetry
        configs = default_fleet_configs()
        events = IoTSimulator(seed=2026).simulate_fleet(
            configs, steps=20, interval_minutes=15
        )
        expected_valid = len(configs) * 20
        self.assertEqual(len(events), expected_valid)

        # Inject one invalid reading (humidity > 100%) to verify DLQ routing
        bad_event = dict(events[0])
        bad_event["humidity_pct"] = 145.0
        stream_payload = list(events) + [bad_event]

        # 2. Stream through Kafka-style broker & consumer
        broker = InMemoryKafkaBroker(num_partitions=4)
        TelemetryProducer(broker, topic=DEFAULT_TELEMETRY_TOPIC).send_batch(
            stream_payload
        )
        consumer = TelemetryConsumer(
            broker,
            topic=DEFAULT_TELEMETRY_TOPIC,
            dlq_topic=DEFAULT_DLQ_TOPIC,
            group_id="integration-pipeline",
        )
        valid_records, dlq_items = consumer.consume_batch(max_records=500)

        self.assertEqual(len(valid_records), expected_valid)
        self.assertEqual(len(dlq_items), 1)
        self.assertEqual(broker.topic_count(DEFAULT_DLQ_TOPIC), 1)

        monitor = KafkaStreamMonitor(broker, topic=DEFAULT_TELEMETRY_TOPIC, lag_threshold=0)
        lag_status = monitor.inspect_groups(["integration-pipeline"])
        self.assertTrue(lag_status["healthy"])
        self.assertEqual(lag_status["groups"]["integration-pipeline"]["total_lag"], 0)

        # 3. Telemetry summary & climate distribution matrix
        summaries = summarize_by_container(valid_records)
        self.assertEqual(len(summaries), len(configs))
        matrix = generate_container_climate_matrix(valid_records, bins=6)
        self.assertEqual(len(matrix["container_rows"]), len(configs))

        # 4. Q10 spoilage kinetics
        fleet_spoilage = compute_fleet_spoilage(valid_records)
        self.assertEqual(len(fleet_spoilage), len(configs))
        for row in fleet_spoilage:
            self.assertIn(row["spoilage_risk"], ("SAFE", "WARNING", "CRITICAL"))
            self.assertGreaterEqual(row["remaining_shelf_life_hours"], 0.0)

        # 5. Reroute arbitrage financial decision
        pricing_rows = load_commodity_pricing(
            str(REPO_ROOT / "data" / "commodity_pricing.csv")
        )
        tonnage_map = {c.container_id: c.tonnage_mt for c in configs}
        decisions = build_fleet_arbitrage_report(
            fleet_spoilage=fleet_spoilage,
            pricing_rows=pricing_rows,
            tonnage_map=tonnage_map,
        )
        self.assertEqual(len(decisions), len(configs))
        self.assertTrue(any(d.reroute_recommended for d in decisions))
        # Results should be sorted descending by arbitrage gain
        gains = [d.spoilage_arbitrage_gain_usd for d in decisions]
        self.assertEqual(gains, sorted(gains, reverse=True))

    def test_dashboard_views_integrate_with_pipeline(self) -> None:
        telemetry_bundle = prepare_container_telemetry_dashboard_data(steps=12, seed=42)
        arbitrage_bundle = prepare_spoilage_arbitrage_dashboard_data(steps=12, seed=42)

        self.assertEqual(telemetry_bundle["kpis"]["total_containers"], 4)
        self.assertEqual(arbitrage_bundle["kpis"]["total_containers"], 4)
        self.assertEqual(
            telemetry_bundle["kpis"]["total_containers"],
            arbitrage_bundle["kpis"]["total_containers"],
        )
        self.assertGreater(arbitrage_bundle["kpis"]["total_arbitrage_gain_usd"], 0.0)


if __name__ == "__main__":
    unittest.main()
