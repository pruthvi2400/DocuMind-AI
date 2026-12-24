import hashlib
import json
from datetime import datetime, timezone
from functools import lru_cache
from itertools import islice
from pathlib import Path
from threading import RLock

import chromadb
from chromadb.config import Settings as ChromaSettings
from pydantic import BaseModel

from app.config import settings
from app.services.chunking import encoder, split_pages
from app.services.pdf_service import DocumentError


class Document(BaseModel):
    id: str
    filename: str
    page_count: int
    chunks: int
    created: str


class Source(BaseModel):
    page: int
    text: str
    score: float | None = None


class Library:
    def __init__(self, path: Path):
        self.lock = RLock()
        self.client = chromadb.PersistentClient(
            path=str(path), settings=ChromaSettings(anonymized_telemetry=False)
        )
        self.collection = self.client.get_or_create_collection(
            "pages_minilm_v1", metadata={"hnsw:space": "cosine"},
            embedding_function=None,
        )

    def documents(self) -> list[Document]:
        with self.lock:
            rows = self.collection.get(where={"first": True}, include=["metadatas"])
        docs = [Document.model_validate(row) for row in rows["metadatas"]]
        return sorted(docs, key=lambda d: d.created, reverse=True)

    def add(self, filename: str, pages: list[str]) -> Document:
        key = hashlib.sha256(json.dumps([filename, pages]).encode()).hexdigest()
        with self.lock:
            existing = self.collection.get(ids=[key + ":0"], include=["metadatas"])
            if existing["ids"]:
                return Document.model_validate(existing["metadatas"][0])
            if len(pages) > 300 or sum(map(len, pages)) > 1500000:
                raise DocumentError("Split this PDF into smaller files (max 300 pages or 1.5M characters).")
            parts = list(islice(split_pages(pages), 1001))
            if not parts or len(parts) > 1000:
                raise DocumentError("Indexing requires between 1 and 1000 text chunks.")
            doc = Document(id=key, filename=filename, page_count=len(pages),
                           chunks=len(parts), created=datetime.now(timezone.utc).isoformat())
            texts = [p.text for p in parts]
            vectors = encoder()(texts)
            self.collection.upsert(
                ids=[f"{key}:{i}" for i in range(len(parts))],
                documents=texts,
                embeddings=[v.tolist() for v in vectors],
                metadatas=[{**doc.model_dump(), "page": p.page, "first": i == 0}
                           for i, p in enumerate(parts)],
            )
            return doc

    def remove(self, key: str) -> None:
        with self.lock:
            self.collection.delete(where={"id": key})

    def passages(self, key: str) -> list[Source]:
        """Read a selected document in order, including sections near the end."""
        with self.lock:
            data = self.collection.get(where={"id": key}, include=["metadatas", "documents"])
        if not data["ids"]:
            raise KeyError(key)
        rows = zip(data["ids"], data["metadatas"], data["documents"])
        return [
            Source(page=meta["page"], text=text)
            for _, meta, text in sorted(rows, key=lambda row: int(row[0].rsplit(":", 1)[1]))
        ]

    def opening(self, key: str) -> tuple[Document, list[Source]]:
        """Fetch up to 16 chunks in reading order, including older indexes."""
        ids = [f"{key}:{i}" for i in range(16)]
        with self.lock:
            rows = self.collection.get(ids=ids, include=["metadatas", "documents"])
        by_id = dict(zip(rows["ids"], zip(rows["metadatas"], rows["documents"])))
        doc = Document.model_validate(by_id[ids[0]][0])
        passages = []
        for chunk_id in ids:
            if chunk_id in by_id:
                meta, text = by_id[chunk_id]
                passages.append(Source(page=meta["page"], text=text))
        return doc, passages


    def search(self, key: str, question: str, limit: int = 4) -> list[Source]:
        with self.lock:
            info = self.collection.get(ids=[key + ":0"], include=["metadatas"])
            if not info["ids"]:
                raise KeyError(key)
            count = info["metadatas"][0]["chunks"]
            results = self.collection.query(
                query_embeddings=[encoder()([question])[0].tolist()],
                where={"id": key}, n_results=min(count, limit),
                include=["metadatas", "documents", "distances"],
            )
        return [
            Source(page=meta["page"], text=text, score=round(1 - distance, 4))
            for meta, text, distance in zip(
                results["metadatas"][0], results["documents"][0], results["distances"][0]
            )
        ]


@lru_cache(maxsize=1)
def library() -> Library:
    return Library(settings.DOCUMIND_DATA)
