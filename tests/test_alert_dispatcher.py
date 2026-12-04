"""Unit tests for Week 4 Day 2 Slack/Email webhook alert dispatcher."""

from pathlib import Path
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.alert_dispatcher import (
    AlertDispatcher,
    AlertThresholdConfig,
    evaluate_alert_triggers,
    format_email_payload,
    format_slack_payload,
)
from src.reroute_optimizer import ArbitrageDecision


def _make_decision(
    container_id: str = "CNT-AVO-01",
    commodity: str = "Avocado",
    remaining_hours: float = 18.0,
    gain_usd: float = 12500.0,
    reroute: bool = True,
) -> ArbitrageDecision:
    return ArbitrageDecision(
        container_id=container_id,
        commodity=commodity,
        tonnage_mt=20.0,
        spot_price_usd_per_mt=2800.0,
        remaining_shelf_life_hours=remaining_hours,
        primary_market="Mumbai",
        primary_eta_hours=24.0,
        primary_net_value_usd=2800.0,
        best_secondary_market="Vellore Cold Hub",
        secondary_distance_km=250.0,
        secondary_eta_hours=4.2,
        secondary_haulage_cost_usd=600.0,
        secondary_cargo_value_usd=48720.0,
        net_secondary_value_usd=48120.0,
        spoilage_arbitrage_gain_usd=gain_usd,
        reroute_recommended=reroute,
        recommendation_reason="Divert to Vellore Cold Hub.",
    )


class TestAlertDispatcher(unittest.TestCase):
    def test_evaluate_alert_triggers_assigns_severity_and_filters(self) -> None:
        decisions = [
            _make_decision("CNT-CRIT", remaining_hours=14.0, gain_usd=5000.0, reroute=True),
            _make_decision("CNT-LOW", remaining_hours=96.0, gain_usd=100.0, reroute=True),
            _make_decision("CNT-NO", remaining_hours=10.0, gain_usd=9000.0, reroute=False),
        ]
        cfg = AlertThresholdConfig(
            min_arbitrage_gain_usd=1000.0,
            max_remaining_shelf_life_hours=48.0,
            require_reroute_recommended=True,
        )
        alerts = evaluate_alert_triggers(decisions, cfg)
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0].container_id, "CNT-CRIT")
        self.assertEqual(alerts[0].severity, "CRITICAL")

    def test_slack_and_email_payload_formatting(self) -> None:
        alerts = evaluate_alert_triggers([_make_decision()])
        slack = format_slack_payload(alerts)
        self.assertIn("blocks", slack)
        self.assertIn("CNT-AVO-01", slack["blocks"][1]["text"]["text"])

        email = format_email_payload(alerts, ["ops@atmosync.io"])
        self.assertEqual(email["alert_count"], 1)
        self.assertEqual(email["recipients"], ["ops@atmosync.io"])
        self.assertIn("Vellore Cold Hub", email["body_text"])

    def test_cooldown_deduplication_and_mock_http_dispatch(self) -> None:
        posted = []

        def fake_post(url: str, payload: dict) -> int:
            posted.append((url, payload))
            return 200

        dispatcher = AlertDispatcher(
            config=AlertThresholdConfig(cooldown_seconds=1800),
            slack_webhook_url="https://hooks.slack.test/services/ABC",
            email_recipients=["ops@atmosync.io"],
            http_post_fn=fake_post,
        )
        decisions = [_make_decision()]

        # First dispatch at t=1000 sends Slack alert
        res1 = dispatcher.dispatch(decisions, dry_run=False, now_epoch=1000.0)
        self.assertEqual(res1["dispatched_count"], 1)
        self.assertEqual(res1["slack_status"], 200)
        self.assertEqual(len(posted), 1)

        # Second dispatch within cooldown (t=1500) is suppressed
        res2 = dispatcher.dispatch(decisions, dry_run=False, now_epoch=1500.0)
        self.assertEqual(res2["dispatched_count"], 0)
        self.assertEqual(res2["suppressed_container_ids"], ["CNT-AVO-01"])
        self.assertEqual(len(posted), 1)

        # Third dispatch after cooldown expires (t=3000) sends again
        res3 = dispatcher.dispatch(decisions, dry_run=False, now_epoch=3000.0)
        self.assertEqual(res3["dispatched_count"], 1)
        self.assertEqual(len(posted), 2)

    def test_validation_errors(self) -> None:
        with self.assertRaises(ValueError):
            AlertThresholdConfig(min_arbitrage_gain_usd=-10.0)
        with self.assertRaises(ValueError):
            AlertThresholdConfig(max_remaining_shelf_life_hours=0.0)
        with self.assertRaises(ValueError):
            format_email_payload([], [])


if __name__ == "__main__":
    unittest.main()
