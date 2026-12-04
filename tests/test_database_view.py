"""Admin sign-in and the Database tab listing the articles in the knowledge base."""

import os

import pytest

django = pytest.importorskip("django")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "webapp.settings")
django.setup()

from django.test import Client  # noqa: E402
from django.test.utils import setup_test_environment  # noqa: E402

from chat.catalog import Article, group_articles  # noqa: E402
from chatbot import views  # noqa: E402

CHUNKS = [
    {"doc_id": "a", "title": "DMC Situation Report", "url": "https://dmc.example/sr.pdf", "event": "cyclone_ditwah",
     "language": "en", "publisher": "DMC", "published": "2025-11-30", "source_id": "dmc_sitrep", "method": "scrape"},
    {"doc_id": "a", "title": "DMC Situation Report", "url": "https://dmc.example/sr.pdf", "event": "cyclone_ditwah"},
    {"doc_id": "b", "title": "Ayudas DANA <script>", "url": "https://gva.example/ayudas", "event": "valencia_dana",
     "language": "es", "source_id": "gva_dana_aid", "method": "scrape"},
    {"doc_id": "c", "title": "Hand-saved note", "url": "file:///data/manual/note.txt", "event": "cyclone_ditwah",
     "language": "ta", "method": "file"},
]


def test_group_articles_counts_chunks_per_document():
    articles = group_articles(CHUNKS)
    assert [(a.title, a.chunks) for a in articles] == [
        ("DMC Situation Report", 2), ("Hand-saved note", 1), ("Ayudas DANA <script>", 1),
    ]
    assert articles[1].link == "" and articles[1].language_name == "Tamil"


@pytest.fixture(scope="module")
def db():
    """A throwaway test database (no pytest-django needed)."""
    from django.test.utils import setup_databases, teardown_databases

    setup_test_environment()
    config = setup_databases(verbosity=0, interactive=False)
    yield
    teardown_databases(config, verbosity=0)


@pytest.fixture
def users(db):
    from django.contrib.auth.models import User

    User.objects.all().delete()
    User.objects.create_user("admin", password="pw-admin-123", is_staff=True)
    User.objects.create_user("visitor", password="pw-visitor-123")


@pytest.fixture(autouse=True)
def fake_store(monkeypatch):
    monkeypatch.setattr(views, "list_articles", lambda: group_articles(CHUNKS))


def test_anonymous_user_is_sent_to_sign_in(users):
    response = Client().get("/database/")
    assert response.status_code == 302 and response.url.startswith("/login/")
    home = Client().get("/").content.decode()
    assert "Admin sign in" in home and 'href="/database/"' not in home


def test_non_admin_cannot_open_database(users):
    client = Client()
    client.login(username="visitor", password="pw-visitor-123")
    assert client.get("/database/").status_code == 302
    assert 'href="/database/"' not in client.get("/").content.decode()


def test_admin_signs_in_and_sees_every_article(users):
    client = Client()
    response = client.post("/login/", {"username": "admin", "password": "pw-admin-123"})
    assert response.status_code == 302 and response.url == "/database/"

    assert 'href="/database/"' in client.get("/").content.decode()   # Database tab appears
    html = client.get("/database/").content.decode()
    assert "3 articles · 4 chunks" in html
    assert '<a href="https://dmc.example/sr.pdf" target="_blank" rel="noopener noreferrer">' in html
    assert "Ayudas DANA &lt;script&gt;" in html                      # titles are escaped
    assert "Hand-saved note" in html and "file:///" not in html
    assert "Spanish" in html and "Cyclone Ditwah" in html


def test_admin_can_filter_by_disaster(users):
    client = Client()
    client.login(username="admin", password="pw-admin-123")
    html = client.get("/database/?event=valencia_dana").content.decode()
    assert "1 article · 1 chunk" in html and "DMC Situation Report" not in html


def test_wrong_password_shows_error(users):
    html = Client().post("/login/", {"username": "admin", "password": "nope"}).content.decode()
    assert "Please enter a correct username and password" in html


def test_sign_out(users):
    client = Client()
    client.login(username="admin", password="pw-admin-123")
    assert client.post("/logout/").status_code == 302
    assert client.get("/database/").status_code == 302


def test_database_survives_a_store_failure(users, monkeypatch):
    def boom():
        raise RuntimeError("chroma locked")

    monkeypatch.setattr(views, "list_articles", boom)
    client = Client()
    client.login(username="admin", password="pw-admin-123")
    assert "Unable to read the knowledge base" in client.get("/database/").content.decode()
