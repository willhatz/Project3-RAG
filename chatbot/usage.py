"""Usage logs for the admin Usage tab (User Story 12): record each query and summarise them."""

from __future__ import annotations

import logging
from datetime import timedelta
from statistics import median

from django.db.models import Avg, Count, Max
from django.db.models.functions import TruncDate
from django.utils import timezone

from chat.catalog import EVENT_NAMES

from .models import QueryLog

log = logging.getLogger(__name__)

MAX_QUESTION_LENGTH = 1000
RECENT_LIMIT = 50
DAILY_LIMIT = 30

PERIODS = {
    "24h": ("Last 24 hours", timedelta(hours=24)),
    "7d": ("Last 7 days", timedelta(days=7)),
    "30d": ("Last 30 days", timedelta(days=30)),
    "all": ("All time", None),
}
DEFAULT_PERIOD = "7d"


def status_for(sources, cited: bool, failed: bool) -> str:
    if failed:
        return QueryLog.ERROR
    if not sources:
        return QueryLog.NO_SOURCES
    return QueryLog.ANSWERED if cited else QueryLog.UNCITED


def record_query(question: str, event: str, response_ms: int, source_count: int, status: str) -> None:
    """Save one query. Never raises: logging must not break the chat page."""
    try:
        QueryLog.objects.create(
            question=question[:MAX_QUESTION_LENGTH],
            event=event,
            response_ms=max(0, int(response_ms)),
            source_count=source_count,
            status=status,
        )
    except Exception:
        log.exception("Could not record the query in the usage log (run `python manage.py migrate`?)")


def usage_summary(event: str = "", period: str = DEFAULT_PERIOD, now=None) -> dict:
    """Totals, response times, queries per day and per disaster, and the most recent queries."""
    now = now or timezone.now()
    logs = QueryLog.objects.all()
    if event:
        logs = logs.filter(event=event)
    delta = PERIODS[period][1]
    if delta is not None:
        logs = logs.filter(created_at__gte=now - delta)

    totals = logs.aggregate(total=Count("id"), avg_ms=Avg("response_ms"), max_ms=Max("response_ms"))
    times = list(logs.values_list("response_ms", flat=True))
    status_counts = dict(logs.values_list("status").annotate(n=Count("id")).values_list("status", "n"))

    daily = list(
        logs.annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(count=Count("id"), avg_ms=Avg("response_ms"))
        .order_by("-day")[:DAILY_LIMIT]
    )
    busiest = max((d["count"] for d in daily), default=0)
    for d in daily:
        d["percent"] = round(100 * d["count"] / busiest) if busiest else 0

    by_event = [
        {"event": row["event"], "name": EVENT_NAMES.get(row["event"], row["event"]),
         "count": row["count"], "avg_ms": row["avg_ms"]}
        for row in logs.values("event").annotate(count=Count("id"), avg_ms=Avg("response_ms")).order_by("-count")
    ]

    recent = list(logs.order_by("-created_at")[:RECENT_LIMIT])
    for entry in recent:
        entry.event_name = EVENT_NAMES.get(entry.event, entry.event)

    return {
        "total": totals["total"],
        "avg_ms": totals["avg_ms"],
        "median_ms": median(times) if times else None,
        "max_ms": totals["max_ms"],
        "errors": status_counts.get(QueryLog.ERROR, 0),
        "no_sources": status_counts.get(QueryLog.NO_SOURCES, 0),
        "first_at": logs.order_by("created_at").values_list("created_at", flat=True).first(),
        "last_at": logs.order_by("-created_at").values_list("created_at", flat=True).first(),
        "daily": daily,
        "by_event": by_event,
        "recent": recent,
    }
