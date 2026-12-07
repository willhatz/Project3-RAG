import pytest

from django.contrib.auth.models import User
from django.test import Client, RequestFactory

from chat.performance import record_request, summary
from chat.sources import Answer
from chatbot import views
from chatbot.models import ChatRequestMetric


def test_record_request_persists_metric(db):
    record_request(event="cyclone_ditwah", question="How many died?", latency_ms=120, success=True)
    metric = ChatRequestMetric.objects.get()
    assert metric.question_len == len("How many died?")
    assert metric.latency_ms == 120 and metric.success is True


def test_summary_aggregates_latency_and_failures(db):
    record_request(event="cyclone_ditwah", question="a", latency_ms=100, success=True)
    record_request(event="cyclone_ditwah", question="bb", latency_ms=300, success=True)
    record_request(event="valencia_dana", question="ccc", latency_ms=200, success=False, error="boom")
    stats = summary()
    assert (stats.total, stats.successes, stats.failures) == (3, 2, 1)
    assert stats.avg_latency_ms == 200.0 and stats.max_latency_ms == 300
    assert stats.success_rate == pytest.approx(66.666, rel=1e-3)


def test_home_records_successful_request(db, monkeypatch):
    monkeypatch.setattr(views, "generate_answer", lambda question, event: Answer("ok"))
    views.home(RequestFactory().post("/", {"question": "hello", "event": "cyclone_ditwah"}))
    assert ChatRequestMetric.objects.get().success is True


def test_home_records_failed_request(db, monkeypatch):
    def boom(question, event):
        raise RuntimeError("backend down")

    monkeypatch.setattr(views, "generate_answer", boom)
    response = views.home(RequestFactory().post("/", {"question": "hello", "event": "cyclone_ditwah"}))
    metric = ChatRequestMetric.objects.get()
    assert metric.success is False and "backend down" in metric.error
    assert "Unable to generate an answer" in response.content.decode()


def test_admin_changelist_shows_summary(db):
    User.objects.create_superuser("admin", "a@example.com", "secret")
    record_request(event="cyclone_ditwah", question="a", latency_ms=250, success=False, error="boom")
    client = Client()
    client.login(username="admin", password="secret")
    response = client.get("/admin/chatbot/chatrequestmetric/")
    html = response.content.decode()
    assert response.status_code == 200
    assert "System performance" in html and "250 ms" in html