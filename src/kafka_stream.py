"""
AtmoSync: Micro-Climate Arbitrage Analytics
Module: kafka_stream.py
Description: Week 3 Day 4 Kafka streaming throughput and consumer-lag monitoring
             entrypoint. Wraps `telemetry_stream` with multi-group offset
             inspection, SLA lag checks, and CLI benchmark execution.
"""

import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Sequence

try:
    from src.telemetry_stream import (
        DEFAULT_DLQ_TOPIC,
        DEFAULT_TELEMETRY_TOPIC,
        InMemoryKafkaBroker,
        TelemetryConsumer,
        TelemetryProducer,
        benchmark_stream_pipeline,
        run_consumer_lag_benchmark,
    )
except ImportError:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from telemetry_stream import (
        DEFAULT_DLQ_TOPIC,
        DEFAULT_TELEMETRY_TOPIC,
        InMemoryKafkaBroker,
        TelemetryConsumer,
        TelemetryProducer,
        benchmark_stream_pipeline,
        run_consumer_lag_benchmark,
    )


class KafkaStreamMonitor:
    """Monitors consumer-group offsets, partition lag, and SLA compliance."""

    def __init__(
        self,
        broker: InMemoryKafkaBroker,
        topic: str = DEFAULT_TELEMETRY_TOPIC,
        lag_threshold: int = 0,
    ) -> None:
        if lag_threshold < 0:
            raise ValueError("lag_threshold must be >= 0.")
        self.broker = broker
        self.topic = topic
        self.lag_threshold = lag_threshold

    def inspect_groups(self, group_ids: Sequence[str]) -> Dict[str, Any]:
        """Returns lag metrics and SLA breach status across all specified groups."""
        if not group_ids:
            raise ValueError("group_ids must contain at least one consumer group.")

        groups: Dict[str, Dict[str, Any]] = {}
        breaching: List[str] = []
        for gid in group_ids:
            lag_info = self.broker.get_consumer_lag(self.topic, gid)
            within_sla = lag_info["total_lag"] <= self.lag_threshold
            if not within_sla:
                breaching.append(gid)
            groups[gid] = {
                "total_lag": lag_info["total_lag"],
                "per_partition_lag": lag_info["per_partition_lag"],
                "within_sla": within_sla,
            }

        return {
            "topic": self.topic,
            "topic_total_messages": self.broker.topic_count(self.topic),
            "lag_threshold": self.lag_threshold,
            "groups": groups,
            "breaching_groups": breaching,
            "healthy": len(breaching) == 0,
        }


__all__ = [
    "DEFAULT_DLQ_TOPIC",
    "DEFAULT_TELEMETRY_TOPIC",
    "InMemoryKafkaBroker",
    "KafkaStreamMonitor",
    "TelemetryConsumer",
    "TelemetryProducer",
    "benchmark_stream_pipeline",
    "run_consumer_lag_benchmark",
]


if __name__ == "__main__":
    print(json.dumps(run_consumer_lag_benchmark(), indent=2))
