"""User Story 12: the admin can see a basic usage log."""

from datetime import timedelta

from django.contrib.auth.models import User
from django.test import Client, RequestFactory
from django.utils import timezone

from chat.sources import Answer, Source
from chat.usage import log_usage, usage_summary
from chatbot import views
from chatbot.models import UsageLogEntry


def _ask(monkeypatch, generate):
    monkeypatch.setattr(views, "generate_answer", generate)
    request = RequestFactory().post("/", {"question": "How many died?", "event": "valencia_dana"})
    return views.home(request)


def test_answered_question_is_logged(db, monkeypatch):
    sources = [Source(1, "Report", url="https://x.example"), Source(2, "Update", url="https://y.example")]
    _ask(monkeypatch, lambda question, event: Answer("224 people died [1].", sources, cited=True))
    entry = UsageLogEntry.objects.get()
    assert (entry.event, entry.question, entry.success, entry.source_count) == (
        "valencia_dana", "How many died?", True, 2)


def test_failed_question_is_logged(db, monkeypatch):
    def boom(question, event):
        raise RuntimeError("backend down")

    _ask(monkeypatch, boom)
    entry = UsageLogEntry.objects.get()
    assert entry.success is False and entry.source_count == 0


def test_empty_question_is_not_logged(db):
    views.home(RequestFactory().post("/", {"question": "   ", "event": "cyclone_ditwah"}))
    assert not UsageLogEntry.objects.exists()


def test_long_question_is_truncated(db):
    log_usage(event="cyclone_ditwah", question="x" * 5000, success=True)
    assert len(UsageLogEntry.objects.get().question) == 1000


def test_summary_counts_recent_and_by_event(db):
    log_usage(event="cyclone_ditwah", question="a", success=True)
    log_usage(event="cyclone_ditwah", question="b", success=True)
    log_usage(event="valencia_dana", question="c", success=False)
    old = UsageLogEntry.objects.get(question="c")
    UsageLogEntry.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=3))

    stats = usage_summary()
    assert (stats.total, stats.last_24h, stats.last_7d) == (3, 2, 3)
    assert stats.by_event == {"cyclone_ditwah": 2, "valencia_dana": 1}


def test_admin_sees_usage_log(db):
    User.objects.create_superuser("admin", "a@example.com", "secret")
    log_usage(event="cyclone_ditwah", question="Where are the shelters?", success=True, source_count=3)
    client = Client()
    client.login(username="admin", password="secret")
    response = client.get("/admin/chatbot/usagelogentry/")
    html = response.content.decode()
    assert response.status_code == 200
    assert "Usage overview" in html and "Where are the shelters?" in html


def test_usage_log_is_read_only_for_admin(db):
    User.objects.create_superuser("admin", "a@example.com", "secret")
    client = Client()
    client.login(username="admin", password="secret")
    assert client.get("/admin/chatbot/usagelogentry/add/").status_code == 403


def test_non_staff_cannot_see_usage_log(db):
    User.objects.create_user("bob", "b@example.com", "secret")
    client = Client()
    client.login(username="bob", password="secret")
    response = client.get("/admin/chatbot/usagelogentry/")
    assert response.status_code == 302
