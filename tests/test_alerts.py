"""
Unit tests for src/alerts.py
Validates Slack Block Kit payload structure, email message formatting,
and automated alert dispatch simulation.
"""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

# Add src to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import alerts
from alerts import (
    format_slack_block_kit_payload,
    format_email_alert_payload,
    dispatch_arbitrage_alert,
    get_alert_history,
)


class TestAlerts(unittest.TestCase):

    def test_slack_block_kit_payload(self):
        container = {
            "container_id": "CONT-TEST-777",
            "commodity": "Hass Avocados",
            "internal_temp_celsius": 16.8,
            "internal_humidity_percent": 65.0,
            "primary_destination": "New Delhi",
            "secondary_destination": "Pune Mandi",
            "hours_to_primary_market": 45.0,
            "hours_to_secondary_market": 4.0,
        }
        evaluation = {
            "spoilage_arbitrage_gain_usd": 48200.0,
            "hours_remaining_shelf_life": 28.5,
        }

        slack = format_slack_block_kit_payload(container, evaluation)
        self.assertEqual(slack["channel"], "#commodities-arbitrage-alerts")
        self.assertIn("blocks", slack)
        self.assertGreaterEqual(len(slack["blocks"]), 3)
        self.assertIn("CONT-TEST-777", slack["blocks"][0]["text"]["text"])

    def test_email_alert_payload(self):
        container = {
            "container_id": "CONT-TEST-888",
            "commodity": "Strawberries",
            "secondary_destination": "Chandigarh",
        }
        evaluation = {
            "spoilage_arbitrage_gain_usd": 32000.0,
            "hours_remaining_shelf_life": 12.0,
        }

        email = format_email_alert_payload(container, evaluation, recipient="trader@infotact.in")
        self.assertEqual(email["recipient"], "trader@infotact.in")
        self.assertIn("CONT-TEST-888", email["subject"])
        self.assertIn("$32,000.00", email["subject"])
        self.assertIn("Chandigarh", email["body"])

    def test_alert_dispatch_and_history(self):
        container = {
            "container_id": "CONT-TEST-999",
            "commodity": "Alphonso Mangoes",
            "secondary_destination": "Nagpur Hub",
        }
        evaluation = {
            "spoilage_arbitrage_gain_usd": 25500.0,
            "alert_level": "CRITICAL_SPOILAGE_RISK",
        }

        with tempfile.TemporaryDirectory() as tmpdir:
            temp_log = Path(tmpdir) / "alert_history.json"
            with patch.object(alerts, "ALERT_LOG_FILE", temp_log):
                receipt = dispatch_arbitrage_alert(container, evaluation, channel="all")
                self.assertEqual(receipt["status"], "DELIVERED_SUCCESSFULLY")
                self.assertEqual(receipt["container_id"], "CONT-TEST-999")
                self.assertEqual(receipt["arbitrage_gain_usd"], 25500.0)

                history = get_alert_history(limit=5)
                self.assertGreaterEqual(len(history), 1)
                self.assertEqual(history[0]["container_id"], "CONT-TEST-999")


if __name__ == "__main__":
    unittest.main(verbosity=2)
