import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from ingest.config import Source  # noqa: E402


class WhitespaceTokenizer:
    """Stand-in for the bge-m3 tokenizer: one token per whitespace-separated word."""

    def __call__(self, text, add_special_tokens=False, return_offsets_mapping=True):
        return {"offset_mapping": [m.span() for m in re.finditer(r"\S+", text)]}


@pytest.fixture
def tokenizer():
    return WhitespaceTokenizer()


@pytest.fixture
def make_source():
    def _make(method="scrape", **options):
        return Source(id="test_src", method=method, region="valencia", event="valencia_dana", options=options)

    return _make


@pytest.fixture(autouse=True)
def no_usage_logging(monkeypatch):
    """Chat-page tests must not write usage logs (User Story 12) to the real db.sqlite3.

    tests/test_usage.py turns logging back on against a throwaway test database.
    """
    views = sys.modules.get("chatbot.views")
    if views is not None:
        monkeypatch.setattr(views, "record_query", lambda *args, **kwargs: None)


@pytest.fixture(scope="session")
def db():
    """A throwaway test database (no pytest-django needed), shared by every test that asks for it."""
    from django.test.utils import (setup_databases, setup_test_environment, teardown_databases,
                                   teardown_test_environment)

    setup_test_environment()
    config = setup_databases(verbosity=0, interactive=False)
    yield
    teardown_databases(config, verbosity=0)
    teardown_test_environment()
