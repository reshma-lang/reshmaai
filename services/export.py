from __future__ import annotations

import json
from pathlib import Path


def write_markdown_report(
    output_path: str | Path,
    paper_name: str,
    summary: dict[str, str],
    concepts: dict,
    slides: list[dict],
    viva: list[dict],
    references: list[str] | None = None,
) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Paper-to-Presentation Report: {paper_name}",
        "",
        "## Structured Summary",
        "",
    ]
    for section, text in summary.items():
        lines.extend([f"### {section}", text, ""])
    lines.extend(["## Key Concepts", ""])
    for key, value in concepts.items():
        lines.append(f"### {key.replace('_', ' ').title()}")
        if isinstance(value, list):
            lines.extend([f"- {item}" for item in value])
        else:
            lines.append(str(value))
        lines.append("")
    lines.extend(["## Slide Outline", ""])
    for idx, slide in enumerate(slides, 1):
        lines.append(f"### Slide {idx}: {slide.get('title', '')}")
        lines.extend([f"- {bullet}" for bullet in slide.get("bullets", [])])
        lines.append("")
    lines.extend(["## Viva Questions With Model Answers", ""])
    for idx, item in enumerate(viva, 1):
        lines.extend([f"### Q{idx}. {item.get('question', '')}", item.get("answer", ""), ""])
    if references:
        lines.extend(["## References", ""])
        lines.extend([f"{idx}. {reference}" for idx, reference in enumerate(references, 1)])
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def write_json(output_path: str | Path, payload: dict) -> Path:
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return path
