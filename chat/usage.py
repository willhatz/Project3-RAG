"""Basic usage log for administrators (User Story 12)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import timedelta

from django.db.models import Count
from django.utils import timezone

from chatbot.models import UsageLogEntry

logger = logging.getLogger(__name__)


@dataclass
class UsageSummary:
    total: int
    last_24h: int
    last_7d: int
    by_event: dict[str, int] = field(default_factory=dict)


def log_usage(*, event: str, question: str, success: bool, source_count: int = 0) -> None:
    """Record one chat question. Never raises: a logging failure must not break the chat."""
    try:
        UsageLogEntry.objects.create(
            event=event[:32],
            question=question[:1000],
            success=success,
            source_count=max(source_count, 0),
        )
    except Exception:
        logger.exception("Could not write usage log entry")


def usage_summary() -> UsageSummary:
    qs = UsageLogEntry.objects.all()
    now = timezone.now()
    by_event = {
        row["event"] or "unknown": row["n"]
        for row in qs.values("event").annotate(n=Count("id")).order_by("-n", "event")
    }
    return UsageSummary(
        total=qs.count(),
        last_24h=qs.filter(created_at__gte=now - timedelta(hours=24)).count(),
        last_7d=qs.filter(created_at__gte=now - timedelta(days=7)).count(),
        by_event=by_event,
    )
