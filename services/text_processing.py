from __future__ import annotations

import re
from collections import Counter


SECTION_PATTERNS = {
    "Abstract": r"\babstract\b",
    "Introduction": r"\bintroduction\b",
    "Methodology": r"\b(methodology|methods?|approach|proposed method)\b",
    "Results": r"\b(results?|experiments?|evaluation)\b",
    "Conclusion": r"\b(conclusion|future work)\b",
}


REFERENCE_HEADING_PATTERN = r"\b(references|bibliography|works cited)\b"


def chunk_text(text: str, chunk_size: int = 1300, overlap: int = 180) -> list[str]:
    words = text.split()
    if not words:
        return []
    chunks = []
    start = 0
    while start < len(words):
        end = min(start + chunk_size, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = max(0, end - overlap)
    return chunks


def extract_section_context(text: str, section: str, max_chars: int = 3500) -> str:
    pattern = SECTION_PATTERNS.get(section)
    if not pattern:
        return text[:max_chars]
    match = re.search(pattern, text, flags=re.IGNORECASE)
    if not match:
        return text[:max_chars]
    return text[match.start() : match.start() + max_chars]


def top_keywords(text: str, limit: int = 12) -> list[str]:
    stop = {
        "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
        "have", "has", "had", "our", "their", "using", "used", "can", "not", "into",
        "based", "paper", "study", "research", "also", "between", "which", "these",
    }
    words = re.findall(r"[A-Za-z][A-Za-z\-]{3,}", text.lower())
    counts = Counter(word for word in words if word not in stop)
    return [word for word, _ in counts.most_common(limit)]


def extractive_summary(text: str, sentences: int = 8) -> str:
    parts = re.split(r"(?<=[.!?])\s+", text)
    parts = [p.strip() for p in parts if len(p.strip()) > 40]
    if not parts:
        return text[:1200]
    keywords = set(top_keywords(text, 18))
    scored = []
    for idx, sentence in enumerate(parts[:300]):
        tokens = set(re.findall(r"[A-Za-z][A-Za-z\-]{3,}", sentence.lower()))
        score = len(tokens & keywords) + (1.0 / (idx + 1))
        scored.append((score, idx, sentence))
    selected = sorted(sorted(scored, reverse=True)[:sentences], key=lambda item: item[1])
    return " ".join(sentence for _, _, sentence in selected)


def extract_references(text: str, limit: int = 20) -> list[str]:
    match = re.search(REFERENCE_HEADING_PATTERN, text, flags=re.IGNORECASE)
    if not match:
        return []

    refs_text = text[match.end() :]
    stop_match = re.search(r"\b(appendix|acknowledg(e)?ments?|author biographies)\b", refs_text, flags=re.IGNORECASE)
    if stop_match:
        refs_text = refs_text[: stop_match.start()]

    candidates = re.split(r"\s(?=\[\d+\])|\n(?=\[\d+\])|\s(?=\d+\.\s+[A-Z])", refs_text)
    references = []
    for candidate in candidates:
        cleaned = " ".join(candidate.strip().split())
        cleaned = re.sub(r"^\[?References\]?\s*", "", cleaned, flags=re.IGNORECASE)
        if len(cleaned) < 35:
            continue
        references.append(cleaned[:650])
        if len(references) >= limit:
            break
    return references
