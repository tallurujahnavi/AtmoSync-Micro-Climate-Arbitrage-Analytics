"""
Unit tests for src/kafka_pipeline.py
Validates Apache Kafka mock topic buffer, producer batch generation,
consumer drain speed, consumer lag monitoring, and pipeline benchmark SLA.
"""

import sys
import unittest
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from kafka_pipeline import (
    MockKafkaTopic,
    KafkaContainerProducer,
    KafkaStreamConsumer,
    run_pipeline_benchmark,
)


class TestKafkaPipeline(unittest.TestCase):

    def test_kafka_topic_publish_consume(self):
        topic = MockKafkaTopic("test-topic")
        self.assertEqual(topic.lag, 0)

        for i in range(10):
            topic.publish({"test_id": i})

        self.assertEqual(topic.lag, 10)
        batch = topic.consume(batch_size=4)
        self.assertEqual(len(batch), 4)
        self.assertEqual(topic.lag, 6)

        remaining = topic.consume(batch_size=10)
        self.assertEqual(len(remaining), 6)
        self.assertEqual(topic.lag, 0)

    def test_producer_consumer_pipeline(self):
        topic = MockKafkaTopic("container-telemetry-stream")
        producer = KafkaContainerProducer(topic)
        consumer = KafkaStreamConsumer(topic)

        offsets = producer.produce_batch(num_containers=8)
        self.assertEqual(len(offsets), 8)
        self.assertEqual(topic.lag, 8)

        stat = consumer.poll_and_land(batch_size=100)
        self.assertEqual(stat["batch_size"], 8)
        self.assertEqual(stat["consumer_lag"], 0)
        self.assertEqual(consumer.total_processed, 8)

    def test_pipeline_benchmark_zero_lag(self):
        benchmark_result = run_pipeline_benchmark(events_to_stream=200)
        self.assertEqual(benchmark_result["status"], "PASSED_ZERO_LAG")
        self.assertEqual(benchmark_result["events_streamed"], 200)
        self.assertEqual(benchmark_result["events_landed_in_dwh"], 200)
        self.assertEqual(benchmark_result["final_consumer_lag"], 0)
        self.assertGreater(benchmark_result["overall_throughput_events_per_sec"], 500.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
