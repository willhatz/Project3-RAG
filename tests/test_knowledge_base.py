from pathlib import Path
from unittest.mock import MagicMock

import pytest

from django.contrib.auth.models import User
from django.test import Client

from chat import knowledge_base
from chat.retriever import get_store
from chatbot import admin as chatbot_admin
from ingest.pipeline import SourceReport


@pytest.fixture(autouse=True)
def clear_store_cache():
    get_store.cache_clear()
    yield
    get_store.cache_clear()


@pytest.fixture
def admin_client(db):
    User.objects.create_superuser("admin", "a@example.com", "secret")
    client = Client()
    client.login(username="admin", password="secret")
    return client


def test_clear_resets_store_and_cache(monkeypatch):
    mock_store = MagicMock()
    monkeypatch.setattr(knowledge_base, "Embedder", lambda model: object())
    monkeypatch.setattr(knowledge_base, "VectorStore", lambda path, collection, embedder: mock_store)
    knowledge_base.clear()
    mock_store.reset.assert_called_once()
    assert get_store.cache_info().currsize == 0


def test_reload_runs_pipeline_and_clears_cache(monkeypatch):
    reports = [SourceReport("src_a", "ok", chunks=3)]
    run = MagicMock(return_value=reports)
    monkeypatch.setattr(knowledge_base, "run", run)
    assert knowledge_base.reload(rebuild=True) == reports
    run.assert_called_once_with(rebuild=True)
    assert get_store.cache_info().currsize == 0


def test_stats_without_chroma(monkeypatch):
    class Settings:
        chroma_path = Path("/missing/chroma")

    monkeypatch.setattr(knowledge_base, "load_config", lambda: (Settings(), []))
    stats = knowledge_base.stats()
    assert stats.total_chunks == 0 and stats.by_source == {}


def test_admin_page_shows_stats_and_buttons(admin_client, monkeypatch):
    monkeypatch.setattr(
        chatbot_admin.knowledge_base, "stats",
        lambda: knowledge_base.KnowledgeBaseStats(5, {"src": 5}),
    )
    response = admin_client.get("/admin/chatbot/knowledgebase/")
    html = response.content.decode()
    assert response.status_code == 200
    assert "Clear knowledge base" in html and "Reload sources" in html and "src" in html


def test_admin_clear_action(admin_client, monkeypatch):
    monkeypatch.setattr(
        chatbot_admin.knowledge_base, "stats",
        lambda: knowledge_base.KnowledgeBaseStats(0, {}),
    )
    clear = MagicMock()
    monkeypatch.setattr(chatbot_admin.knowledge_base, "clear", clear)
    response = admin_client.post("/admin/chatbot/knowledgebase/", {"action": "clear"})
    clear.assert_called_once()
    assert "Knowledge base cleared." in response.content.decode()


def test_admin_page_requires_login(db):
    assert Client().get("/admin/chatbot/knowledgebase/").status_code == 302