from __future__ import annotations

from dataclasses import dataclass

from django.db.models import Avg, Count, Max, Q

from chatbot.models import ChatRequestMetric


@dataclass
class PerformanceSummary:
    total: int
    successes: int
    failures: int
    success_rate: float
    avg_latency_ms: float
    max_latency_ms: int


def record_request(*, event: str, question: str, latency_ms: int, success: bool, error: str = "") -> None:
    ChatRequestMetric.objects.create(
        event=event[:32],
        question_len=len(question),
        latency_ms=max(latency_ms, 0),
        success=success,
        error=error[:500],
    )


def summary() -> PerformanceSummary:
    qs = ChatRequestMetric.objects.all()
    total = qs.count()
    if total == 0:
        return PerformanceSummary(0, 0, 0, 0.0, 0.0, 0)

    aggregates = qs.aggregate(
        successes=Count("id", filter=Q(success=True)),
        failures=Count("id", filter=Q(success=False)),
        avg_latency_ms=Avg("latency_ms"),
        max_latency_ms=Max("latency_ms"),
    )
    successes = aggregates["successes"] or 0
    failures = aggregates["failures"] or 0
    avg_latency = float(aggregates["avg_latency_ms"] or 0)
    max_latency = int(aggregates["max_latency_ms"] or 0)
    success_rate = (successes / total) * 100 if total else 0.0
    return PerformanceSummary(
        total=total,
        successes=successes,
        failures=failures,
        success_rate=success_rate,
        avg_latency_ms=avg_latency,
        max_latency_ms=max_latency,
    )


def recent_requests(limit: int = 50):
    return ChatRequestMetric.objects.order_by("-created_at")[:limit]