from __future__ import annotations

from dataclasses import dataclass

from ingest.config import load_config
from ingest.pipeline import SourceReport, run
from ingest.store import Embedder, VectorStore

from chat.retriever import get_store


@dataclass
class KnowledgeBaseStats:
    total_chunks: int
    by_source: dict[str, int]


def stats() -> KnowledgeBaseStats:
    settings, _ = load_config()
    if not settings.chroma_path.exists():
        return KnowledgeBaseStats(0, {})

    store = VectorStore(settings.chroma_path, settings.collection)
    by_source = store.counts_by_source()
    return KnowledgeBaseStats(sum(by_source.values()), by_source)


def clear() -> None:
    settings, _ = load_config()
    embedder = Embedder(settings.embed_model)
    store = VectorStore(settings.chroma_path, settings.collection, embedder)
    store.reset()
    get_store.cache_clear()


def reload(*, rebuild: bool = False) -> list[SourceReport]:
    reports = run(rebuild=rebuild)
    get_store.cache_clear()
    return reports