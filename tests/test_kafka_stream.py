"""Unit tests for Week 3 Day 4 Kafka stream throughput & consumer lag checks."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.iot_simulator import IoTSimulator, default_fleet_configs
from src.kafka_stream import (
    DEFAULT_TELEMETRY_TOPIC,
    InMemoryKafkaBroker,
    KafkaStreamMonitor,
    TelemetryConsumer,
    TelemetryProducer,
    run_consumer_lag_benchmark,
)


class TestKafkaStreamLagChecks(unittest.TestCase):
    def test_multi_group_offsets_are_independent(self) -> None:
        events = IoTSimulator(seed=7).simulate_fleet(
            default_fleet_configs(), steps=10, interval_minutes=15
        )
        broker = InMemoryKafkaBroker(num_partitions=4)
        TelemetryProducer(broker).send_batch(events)

        ingest_consumer = TelemetryConsumer(broker, group_id="group-ingest")
        scorer_consumer = TelemetryConsumer(broker, group_id="group-scorer")

        valid_ingest, dlq_ingest = ingest_consumer.consume_batch(max_records=100)
        self.assertEqual(len(valid_ingest), len(events))
        self.assertEqual(dlq_ingest, [])

        monitor = KafkaStreamMonitor(broker, topic=DEFAULT_TELEMETRY_TOPIC, lag_threshold=0)
        status = monitor.inspect_groups(["group-ingest", "group-scorer"])

        self.assertTrue(status["groups"]["group-ingest"]["within_sla"])
        self.assertEqual(status["groups"]["group-ingest"]["total_lag"], 0)
        self.assertFalse(status["groups"]["group-scorer"]["within_sla"])
        self.assertEqual(status["groups"]["group-scorer"]["total_lag"], len(events))
        self.assertEqual(status["breaching_groups"], ["group-scorer"])
        self.assertFalse(status["healthy"])

        # Draining the second group brings all groups into SLA compliance
        scorer_consumer.consume_batch(max_records=100)
        status_after = monitor.inspect_groups(["group-ingest", "group-scorer"])
        self.assertTrue(status_after["healthy"])
        self.assertEqual(status_after["breaching_groups"], [])

    def test_run_consumer_lag_benchmark_converges_to_zero_lag(self) -> None:
        report = run_consumer_lag_benchmark(
            steps_per_container=20,
            num_partitions=4,
            group_ids=("g1", "g2"),
            batch_size=25,
            lag_threshold=0,
            seed=99,
        )

        self.assertEqual(report["events_published"], 80)  # 4 containers x 20 steps
        self.assertEqual(sum(report["partition_distribution"].values()), 80)
        self.assertEqual(report["max_final_lag"], 0)
        self.assertTrue(report["all_groups_within_sla"])
        self.assertGreater(report["throughput_events_per_sec"], 0.0)

        for gid in ("g1", "g2"):
            grp = report["consumer_groups"][gid]
            self.assertEqual(grp["initial_lag"], 80)
            self.assertEqual(grp["final_lag"], 0)
            self.assertEqual(grp["valid_consumed"], 80)
            self.assertEqual(grp["dlq_routed"], 0)
            self.assertGreaterEqual(grp["batches_processed"], 3)
            self.assertTrue(grp["within_sla"])

    def test_validation_errors(self) -> None:
        broker = InMemoryKafkaBroker(num_partitions=2)
        with self.assertRaises(ValueError):
            KafkaStreamMonitor(broker, lag_threshold=-1)
        with self.assertRaises(ValueError):
            KafkaStreamMonitor(broker).inspect_groups([])
        with self.assertRaises(ValueError):
            run_consumer_lag_benchmark(batch_size=0)
        with self.assertRaises(ValueError):
            run_consumer_lag_benchmark(lag_threshold=-5)


if __name__ == "__main__":
    unittest.main()
