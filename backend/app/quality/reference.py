"""Builds a knowledge base straight from the labelled sample files, without a database. Used by tests and the benchmark."""
from __future__ import annotations

import uuid
from functools import lru_cache
from pathlib import Path

from ..core.config import get_settings
from ..services import ingest
from ..services.retrieval import Entry, Index, embedder
from ..services.verification import CatalogueItem, Fact, KnowledgeBase

APPROVED = ("sample_catalogue.csv", "sample_wearing_guide.docx", "sample_policies.txt", "sample_approved_claims.md")


@lru_cache(maxsize=4)
def sample_knowledge(files: tuple[str, ...] = APPROVED, embeddings: bool = False) -> KnowledgeBase:
    folder = Path(get_settings().datasets_dir) / "knowledge"
    base, entries = KnowledgeBase(), []
    for name in files:
        path = folder / name
        found = ingest.ingest(path.read_bytes(), path.suffix)
        version = uuid.uuid5(uuid.NAMESPACE_URL, name)
        for f in found.facts:
            base.add(Fact(f.subject, f.attribute, tuple(f.values), f.source_text, f.location, version, name, True))
        for p in found.products:
            if p.gemstone:
                base.products.setdefault(p.gemstone, []).append(CatalogueItem(p.sku, p.name, p.gemstone, p.price_inr, p.price_unit, p.url, p.attributes, version, name, True))
        vectors = embedder.encode([x.text for x in found.passages], "passage") if embeddings and embedder.available and found.passages else [None] * len(found.passages)
        entries += [Entry(uuid.uuid4(), version, name, "sample", x.heading, x.location, x.text, True, v) for x, v in zip(found.passages, vectors, strict=True)]
        base.versions.append({"id": str(version), "title": name, "version": 1, "sample": True})
    base.index = Index(entries)
    return base
