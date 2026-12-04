"""The articles stored in the knowledge base, for the admin Database tab.

Chroma stores chunks, not articles: every chunk carries its document's metadata (title, url,
publisher, ...). This module groups the chunks back into one row per article. It reads metadata
only, so it never loads the embedding model.
"""

from __future__ import annotations

from dataclasses import dataclass

from chat.sources import LANGUAGE_NAMES
from ingest.config import load_config

EVENT_NAMES = {
    "cyclone_ditwah": "Cyclone Ditwah",
    "valencia_dana": "Valencia DANA",
    "general": "General",
}


@dataclass
class Article:
    title: str
    url: str = ""
    publisher: str = ""
    published: str = ""
    language: str = ""
    event: str = ""
    region: str = ""
    method: str = ""
    source_id: str = ""
    ingested_at: str = ""
    chunks: int = 0

    @property
    def link(self) -> str:
        """URL safe to render as a hyperlink (hand-saved files have none)."""
        return self.url if self.url.startswith(("http://", "https://")) else ""

    @property
    def language_name(self) -> str:
        return LANGUAGE_NAMES.get(self.language, self.language)

    @property
    def event_name(self) -> str:
        return EVENT_NAMES.get(self.event, self.event)


def group_articles(metadatas: list[dict]) -> list[Article]:
    """Chunk metadata -> one ``Article`` per document, sorted by event then title."""
    articles: dict[str, Article] = {}
    for meta in metadatas:
        meta = meta or {}
        key = str(meta.get("doc_id") or meta.get("url") or meta.get("title") or meta.get("source_id") or "?")
        article = articles.get(key)
        if article is None:
            article = articles[key] = Article(
                title=str(meta.get("title") or "Untitled"),
                url=str(meta.get("url") or ""),
                publisher=str(meta.get("publisher") or ""),
                published=str(meta.get("published") or ""),
                language=str(meta.get("language") or ""),
                event=str(meta.get("event") or ""),
                region=str(meta.get("region") or ""),
                method=str(meta.get("method") or ""),
                source_id=str(meta.get("source_id") or ""),
                ingested_at=str(meta.get("ingested_at") or ""),
            )
        article.chunks += 1
    return sorted(articles.values(), key=lambda a: (a.event, a.title.lower()))


def list_articles() -> list[Article]:
    """Every article currently in the Chroma collection the chatbot retrieves from."""
    settings, _ = load_config()
    if not settings.chroma_path.exists():   # nothing ingested yet
        return []

    import chromadb

    client = chromadb.PersistentClient(path=str(settings.chroma_path))
    try:
        collection = client.get_collection(settings.collection)
    except Exception:   # collection not created yet
        return []
    result = collection.get(include=["metadatas"])
    return group_articles(result.get("metadatas") or [])
