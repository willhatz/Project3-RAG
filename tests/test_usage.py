"""User Story 12: administrators can view usage logs (number of queries, timestamps, response times)."""

import os
from datetime import timedelta

import pytest

django = pytest.importorskip("django")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "webapp.settings")
django.setup()

from django.test import Client  # noqa: E402
from django.utils import timezone  # noqa: E402

from chat.sources import Answer, Source  # noqa: E402
from chatbot import usage, views  # noqa: E402
from chatbot.models import QueryLog  # noqa: E402

SOURCE = Source(1, "Cyclone update", url="https://tnh.example/a", passage="643 deaths.", cited=True)


@pytest.fixture
def logging_on(db, monkeypatch):
    """Turn usage logging back on (conftest turns it off) and start from an empty log."""
    monkeypatch.setattr(views, "record_query", usage.record_query)
    QueryLog.objects.all().delete()


@pytest.fixture
def admin(db):
    from django.contrib.auth.models import User

    User.objects.filter(username__in=["usage-admin", "usage-visitor"]).delete()
    User.objects.create_user("usage-admin", password="pw-admin-123", is_staff=True)
    User.objects.create_user("usage-visitor", password="pw-visitor-123")
    client = Client()
    client.login(username="usage-admin", password="pw-admin-123")
    return client


def _ask(monkeypatch, answer, question="How many died?", event="cyclone_ditwah"):
    if isinstance(answer, Exception):
        def fake(question, event):
            raise answer
    else:
        def fake(question, event):
            return answer
    monkeypatch.setattr(views, "generate_answer", fake)
    return Client().post("/", {"question": question, "event": event})


def _log(minutes_ago=0, **fields):
    entry = QueryLog.objects.create(**{"question": "q", "event": "cyclone_ditwah", "response_ms": 100,
                                       "status": QueryLog.ANSWERED, **fields})
    QueryLog.objects.filter(pk=entry.pk).update(created_at=timezone.now() - timedelta(minutes=minutes_ago))
    return entry


def test_each_question_is_logged_with_time_and_outcome(logging_on, monkeypatch):
    _ask(monkeypatch, Answer("643 people died [1].", [SOURCE], cited=True))
    _ask(monkeypatch, Answer("Nothing found."), event="valencia_dana")
    _ask(monkeypatch, RuntimeError("ollama down"))

    entries = list(QueryLog.objects.order_by("created_at"))
    assert [(e.event, e.status, e.source_count) for e in entries] == [
        ("cyclone_ditwah", QueryLog.ANSWERED, 1),
        ("valencia_dana", QueryLog.NO_SOURCES, 0),
        ("cyclone_ditwah", QueryLog.ERROR, 0),
    ]
    assert all(e.question == "How many died?" and e.response_ms >= 0 and e.created_at for e in entries)


def test_empty_questions_and_page_views_are_not_logged(logging_on, monkeypatch):
    Client().get("/")
    _ask(monkeypatch, Answer("x"), question="   ")
    assert QueryLog.objects.count() == 0


def test_chat_still_works_if_the_log_table_is_missing(logging_on, monkeypatch):
    def broken(**kwargs):
        raise RuntimeError("no such table: chatbot_querylog")

    monkeypatch.setattr(QueryLog.objects, "create", broken)
    response = _ask(monkeypatch, Answer("643 people died [1].", [SOURCE], cited=True))
    assert response.status_code == 200 and "643 people died" in response.content.decode()


def test_usage_tab_is_admin_only(logging_on, admin):
    assert Client().get("/usage/").status_code == 302
    visitor = Client()
    visitor.login(username="usage-visitor", password="pw-visitor-123")
    assert visitor.get("/usage/").status_code == 302
    assert 'href="/usage/"' not in visitor.get("/").content.decode()
    assert 'href="/usage/"' in admin.get("/").content.decode()


def test_usage_page_shows_counts_timestamps_and_response_times(logging_on, admin):
    _log(response_ms=100, question="Where are shelters <b>?")
    _log(response_ms=300, event="valencia_dana", status=QueryLog.NO_SOURCES, source_count=0)
    _log(response_ms=800, status=QueryLog.ERROR)
    _log(minutes_ago=60 * 24 * 10, response_ms=5000)          # older than the default 7 days

    html = admin.get("/usage/").content.decode()
    assert "3 queries" in html
    assert "400 <small>ms</small>" in html                      # average
    assert "300 <small>ms</small>" in html                      # median
    assert "800 <small>ms</small>" in html                      # slowest
    assert "Where are shelters &lt;b&gt;?" in html              # questions are escaped
    assert timezone.now().strftime("%Y-%m-%d") in html          # timestamps
    assert "Valencia DANA" in html and "Error" in html

    assert "4 queries" in admin.get("/usage/?period=all").content.decode()
    filtered = admin.get("/usage/?event=valencia_dana").content.decode()
    assert "1 query" in filtered and "Where are shelters" not in filtered


def test_usage_page_with_no_queries(logging_on, admin):
    html = admin.get("/usage/?period=bogus&event=bogus").content.decode()
    assert "No queries recorded" in html


def test_usage_page_survives_a_database_failure(logging_on, admin, monkeypatch):
    def boom(**kwargs):
        raise RuntimeError("no such table")

    monkeypatch.setattr(views, "usage_summary", boom)
    assert "Unable to read the usage log" in admin.get("/usage/").content.decode()
