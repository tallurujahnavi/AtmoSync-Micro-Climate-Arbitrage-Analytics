"""
AtmoSync: Micro-Climate Arbitrage Analytics
Module: alert_dispatcher.py
Description: Week 4 Day 2 — Automated Slack webhook and Email alert dispatcher
             triggered by spoilage risk and net arbitrage gain thresholds.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any, Callable, Dict, List, Optional, Sequence
import urllib.request

try:
    from src.reroute_optimizer import ArbitrageDecision
except ImportError:
    SRC_DIR = Path(__file__).resolve().parent
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    from reroute_optimizer import ArbitrageDecision


@dataclass(frozen=True)
class AlertThresholdConfig:
    """Thresholds controlling when a container triggers an operational alert."""

    min_arbitrage_gain_usd: float = 500.0
    max_remaining_shelf_life_hours: float = 48.0
    require_reroute_recommended: bool = True
    cooldown_seconds: int = 1800

    def __post_init__(self) -> None:
        if self.min_arbitrage_gain_usd < 0:
            raise ValueError("min_arbitrage_gain_usd must be >= 0.")
        if self.max_remaining_shelf_life_hours <= 0:
            raise ValueError("max_remaining_shelf_life_hours must be > 0.")
        if self.cooldown_seconds < 0:
            raise ValueError("cooldown_seconds must be >= 0.")


@dataclass(frozen=True)
class AlertEvent:
    """Normalized alert payload ready for Slack or Email delivery."""

    container_id: str
    commodity: str
    severity: str
    remaining_shelf_life_hours: float
    best_secondary_market: str
    spoilage_arbitrage_gain_usd: float
    recommendation_reason: str
    created_at_utc: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )


def evaluate_alert_triggers(
    decisions: Sequence[ArbitrageDecision],
    config: Optional[AlertThresholdConfig] = None,
) -> List[AlertEvent]:
    """Filters arbitrage decisions into actionable AlertEvent records."""
    cfg = config or AlertThresholdConfig()
    alerts: List[AlertEvent] = []

    for dec in decisions:
        if cfg.require_reroute_recommended and not dec.reroute_recommended:
            continue

        gain_breach = dec.spoilage_arbitrage_gain_usd >= cfg.min_arbitrage_gain_usd
        shelf_life_breach = (
            dec.remaining_shelf_life_hours <= cfg.max_remaining_shelf_life_hours
        )
        if not (gain_breach or shelf_life_breach):
            continue

        if dec.remaining_shelf_life_hours <= 24.0:
            severity = "CRITICAL"
        elif shelf_life_breach or dec.spoilage_arbitrage_gain_usd >= cfg.min_arbitrage_gain_usd * 2:
            severity = "HIGH"
        else:
            severity = "MEDIUM"

        alerts.append(
            AlertEvent(
                container_id=dec.container_id,
                commodity=dec.commodity,
                severity=severity,
                remaining_shelf_life_hours=dec.remaining_shelf_life_hours,
                best_secondary_market=dec.best_secondary_market,
                spoilage_arbitrage_gain_usd=dec.spoilage_arbitrage_gain_usd,
                recommendation_reason=dec.recommendation_reason,
            )
        )

    return alerts


def format_slack_payload(alerts: Sequence[AlertEvent]) -> Dict[str, Any]:
    """Builds a Slack Incoming Webhook JSON payload."""
    if not alerts:
        return {"text": "AtmoSync Fleet Status: All containers within thresholds."}

    lines = [
        f"*[{a.severity}] {a.container_id} ({a.commodity})* → Divert to *{a.best_secondary_market}* "
        f"| Gain: *${a.spoilage_arbitrage_gain_usd:,.2f}* | Shelf-life: *{a.remaining_shelf_life_hours:.1f} h*"
        for a in alerts
    ]
    return {
        "text": f"AtmoSync Spoilage Arbitrage Alert ({len(alerts)} container(s))",
        "blocks": [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"AtmoSync Arbitrage Dispatch ({len(alerts)} Alert(s))",
                },
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": "\n".join(lines)},
            },
        ],
    }


def format_email_payload(
    alerts: Sequence[AlertEvent],
    recipients: Sequence[str],
) -> Dict[str, Any]:
    """Builds a structured Email alert payload (subject, recipients, text body)."""
    if not recipients:
        raise ValueError("recipients must contain at least one email address.")

    subject = (
        f"[AtmoSync] {len(alerts)} Spoilage Arbitrage Reroute Alert(s)"
        if alerts
        else "[AtmoSync] Fleet Climate Status OK"
    )
    body_lines = [
        f"- [{a.severity}] {a.container_id} ({a.commodity}): "
        f"divert to {a.best_secondary_market}, "
        f"net gain ${a.spoilage_arbitrage_gain_usd:,.2f}, "
        f"remaining shelf-life {a.remaining_shelf_life_hours:.1f} h. "
        f"Reason: {a.recommendation_reason}"
        for a in alerts
    ]
    return {
        "recipients": list(recipients),
        "subject": subject,
        "body_text": "\n".join(body_lines) if body_lines else "No alerts triggered.",
        "alert_count": len(alerts),
    }


def _default_http_post(url: str, payload: Dict[str, Any]) -> int:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return int(resp.status)


class AlertDispatcher:
    """Dispatches Slack/Email alerts with cooldown-based deduplication."""

    def __init__(
        self,
        config: Optional[AlertThresholdConfig] = None,
        slack_webhook_url: Optional[str] = None,
        email_recipients: Optional[Sequence[str]] = None,
        http_post_fn: Optional[Callable[[str, Dict[str, Any]], int]] = None,
    ) -> None:
        self.config = config or AlertThresholdConfig()
        self.slack_webhook_url = slack_webhook_url
        self.email_recipients = list(email_recipients or [])
        self._http_post = http_post_fn or _default_http_post
        self._last_sent_epoch: Dict[str, float] = {}

    def dispatch(
        self,
        decisions: Sequence[ArbitrageDecision],
        dry_run: bool = True,
        now_epoch: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Evaluates decisions, suppresses alerts within cooldown, and dispatches
        Slack and/or Email payloads.
        """
        now = (
            now_epoch
            if now_epoch is not None
            else datetime.now(timezone.utc).timestamp()
        )
        raw_alerts = evaluate_alert_triggers(decisions, self.config)

        active_alerts: List[AlertEvent] = []
        suppressed_ids: List[str] = []
        for alert in raw_alerts:
            last_ts = self._last_sent_epoch.get(alert.container_id)
            if (
                last_ts is not None
                and (now - last_ts) < self.config.cooldown_seconds
            ):
                suppressed_ids.append(alert.container_id)
                continue
            active_alerts.append(alert)
            self._last_sent_epoch[alert.container_id] = now

        slack_payload = format_slack_payload(active_alerts)
        email_payload = (
            format_email_payload(active_alerts, self.email_recipients)
            if self.email_recipients
            else None
        )

        slack_status: Optional[int] = None
        if active_alerts and not dry_run and self.slack_webhook_url:
            slack_status = self._http_post(self.slack_webhook_url, slack_payload)

        return {
            "dry_run": dry_run,
            "triggered_count": len(raw_alerts),
            "dispatched_count": len(active_alerts),
            "suppressed_container_ids": suppressed_ids,
            "slack_status": slack_status,
            "slack_payload": slack_payload,
            "email_payload": email_payload,
        }
