from __future__ import annotations

import hashlib
import math
import re
import uuid

from services.text_processing import chunk_text


class HashEmbeddingFunction:
    def __init__(self, dimensions: int = 384):
        self.dimensions = dimensions

    def __call__(self, input: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in input]

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self.dimensions
        tokens = re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", text.lower())
        for token in tokens:
            digest = hashlib.md5(token.encode("utf-8")).hexdigest()
            index = int(digest[:8], 16) % self.dimensions
            sign = 1 if int(digest[8:10], 16) % 2 == 0 else -1
            vector[index] += sign
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class PaperRAG:
    def __init__(self, text: str, persist_dir: str):
        self.text = text
        self.chunks = chunk_text(text)
        self.persist_dir = persist_dir
        self.collection = None
        self._build()

    def search(self, query: str, k: int = 5) -> list[str]:
        lexical_docs = self._lexical_search(query, k=k)
        if self.collection:
            try:
                result = self.collection.query(query_texts=[query], n_results=min(k, len(self.chunks)))
                vector_docs = result.get("documents", [[]])[0]
                return _dedupe(lexical_docs + vector_docs)[:k]
            except Exception:
                return lexical_docs
        return lexical_docs

    def _lexical_search(self, query: str, k: int = 5) -> list[str]:
        query_terms = set(re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", query.lower()))
        scored = []
        for index, chunk in enumerate(self.chunks):
            terms = set(re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", chunk.lower()))
            overlap = len(query_terms & terms)
            phrase_bonus = sum(1 for term in query_terms if term in chunk.lower())
            early_bonus = 1.0 / (index + 1)
            scored.append((overlap * 3 + phrase_bonus + early_bonus, chunk))
        return [chunk for _, chunk in sorted(scored, reverse=True)[:k]]

    def context(self, query: str, k: int = 5, max_chars: int = 9000) -> str:
        docs = self.search(query, k=k)
        return "\n\n---\n\n".join(docs)[:max_chars]

    def _build(self) -> None:
        if not self.chunks:
            return
        try:
            import chromadb
            from chromadb.config import Settings

            client = chromadb.PersistentClient(
                path=self.persist_dir,
                settings=Settings(anonymized_telemetry=False),
            )
            collection_name = f"paper_{uuid.uuid4().hex[:12]}"
            self.collection = client.get_or_create_collection(
                collection_name,
                embedding_function=HashEmbeddingFunction(),
            )
            self.collection.add(
                documents=self.chunks,
                ids=[f"chunk_{idx}" for idx in range(len(self.chunks))],
            )
        except Exception:
            self.collection = None


def _dedupe(items: list[str]) -> list[str]:
    seen = set()
    unique = []
    for item in items:
        key = item[:180]
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique
