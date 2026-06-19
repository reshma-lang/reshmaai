from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path


@dataclass
class PaperVisual:
    path: str
    title: str
    page: int
    kind: str


def extract_pdf_visuals(file_name: str, file_bytes: bytes, output_dir: str | Path, max_assets: int = 6) -> list[PaperVisual]:
    if not file_name.lower().endswith(".pdf"):
        return []

    try:
        import fitz
    except Exception:
        return []

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    visuals: list[PaperVisual] = []

    document = fitz.open(stream=file_bytes, filetype="pdf")
    try:
        for page_index in range(len(document)):
            page = document[page_index]
            for image_index, image in enumerate(page.get_images(full=True)):
                if len(visuals) >= max_assets:
                    return visuals
                xref = image[0]
                width = image[2]
                height = image[3]
                if width < 180 or height < 120:
                    continue
                extracted = document.extract_image(xref)
                extension = extracted.get("ext", "png")
                image_bytes = extracted["image"]
                path = output_dir / f"figure_p{page_index + 1}_{image_index + 1}.{extension}"
                path.write_bytes(image_bytes)
                visuals.append(
                    PaperVisual(
                        path=str(path),
                        title=f"Figure from page {page_index + 1}",
                        page=page_index + 1,
                        kind="figure",
                    )
                )

        if visuals:
            return visuals

        # Fallback for papers where figures are not exposed as embedded images.
        for page_index in range(min(len(document), max_assets)):
            page = document[page_index]
            pixmap = page.get_pixmap(matrix=fitz.Matrix(1.4, 1.4), alpha=False)
            path = output_dir / f"page_snapshot_{page_index + 1}.png"
            pixmap.save(path)
            visuals.append(
                PaperVisual(
                    path=str(path),
                    title=f"Paper page snapshot {page_index + 1}",
                    page=page_index + 1,
                    kind="page_snapshot",
                )
            )
    finally:
        document.close()

    return visuals
