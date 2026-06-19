from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from pypdf import PdfReader


@dataclass
class LoadedPaper:
    file_name: str
    text: str
    page_count: int


def load_uploaded_paper(file_name: str, file_bytes: bytes) -> LoadedPaper:
    suffix = Path(file_name).suffix.lower()
    if suffix == ".pdf":
        return _load_pdf(file_name, file_bytes)
    if suffix in {".txt", ".md"}:
        text = file_bytes.decode("utf-8", errors="ignore")
        return LoadedPaper(file_name=file_name, text=_normalize_text(text), page_count=1)
    raise ValueError("Upload a PDF, TXT, or Markdown research paper.")


def _load_pdf(file_name: str, file_bytes: bytes) -> LoadedPaper:
    reader = PdfReader(BytesIO(file_bytes))
    pages = []
    for index, page in enumerate(reader.pages, 1):
        page_text = page.extract_text() or ""
        if page_text.strip():
            pages.append(f"[Page {index}]\n{page_text}")
    return LoadedPaper(
        file_name=file_name,
        text=_normalize_text("\n\n".join(pages)),
        page_count=len(reader.pages),
    )


def _normalize_text(text: str) -> str:
    lines = [line.strip() for line in text.replace("\x00", " ").splitlines()]
    compact = "\n".join(line for line in lines if line)
    return " ".join(compact.split())
