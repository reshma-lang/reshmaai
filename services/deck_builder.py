from __future__ import annotations

from pathlib import Path
from textwrap import shorten

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

from services.visual_extractor import PaperVisual


def build_pptx(
    slides: list[dict],
    output_path: str | Path,
    paper_name: str = "Research Paper",
    visual_assets: list[PaperVisual] | None = None,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    visual_assets = visual_assets or []

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    total = len(slides) + len(visual_assets)
    for idx, slide_data in enumerate(slides):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        _add_background(slide)
        if idx == 0:
            _add_cover(slide, slide_data, paper_name)
        elif "workflow" in slide_data.get("title", "").lower() or "method" in slide_data.get("title", "").lower():
            _add_title(slide, slide_data.get("title", f"Slide {idx + 1}"))
            _add_process(slide, slide_data.get("bullets", []))
        else:
            _add_title(slide, slide_data.get("title", f"Slide {idx + 1}"))
            _add_bullets(slide, slide_data.get("bullets", []))
        _add_footer(slide, idx + 1, total)
        notes = slide_data.get("speaker_notes")
        if notes:
            slide.notes_slide.notes_text_frame.text = str(notes)

    for asset_index, asset in enumerate(visual_assets):
        slide_number = len(slides) + asset_index + 1
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        _add_background(slide)
        _add_title(slide, f"Visual Evidence: Page {asset.page}")
        _add_visual(slide, asset)
        _add_footer(slide, slide_number, total)
        slide.notes_slide.notes_text_frame.text = (
            f"This visual was extracted from page {asset.page} of the uploaded paper. "
            "Use it to explain the paper's method, result, table, architecture, or evidence."
        )

    prs.save(output_path)
    return output_path


def _add_background(slide):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = RGBColor(246, 248, 252)
    top_bar = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(13.333), Inches(0.18))
    top_bar.fill.solid()
    top_bar.fill.fore_color.rgb = RGBColor(15, 23, 42)
    top_bar.line.fill.background()
    accent = slide.shapes.add_shape(1, Inches(0), Inches(0), Inches(0.12), Inches(7.5))
    accent.fill.solid()
    accent.fill.fore_color.rgb = RGBColor(20, 184, 166)
    accent.line.fill.background()


def _add_title(slide, title: str):
    box = slide.shapes.add_textbox(Inches(0.65), Inches(0.45), Inches(11.9), Inches(0.75))
    frame = box.text_frame
    frame.clear()
    paragraph = frame.paragraphs[0]
    paragraph.text = shorten(str(title), width=86, placeholder="...")
    paragraph.font.bold = True
    paragraph.font.size = Pt(30)
    paragraph.font.color.rgb = RGBColor(15, 23, 42)


def _add_cover(slide, slide_data: dict, paper_name: str):
    hero = slide.shapes.add_shape(1, Inches(0.12), Inches(0.18), Inches(13.213), Inches(7.32))
    hero.fill.solid()
    hero.fill.fore_color.rgb = RGBColor(15, 23, 42)
    hero.line.fill.background()
    panel = slide.shapes.add_shape(1, Inches(0.85), Inches(0.9), Inches(11.7), Inches(5.6))
    panel.fill.solid()
    panel.fill.fore_color.rgb = RGBColor(255, 255, 255)
    panel.line.color.rgb = RGBColor(226, 232, 240)

    title_box = slide.shapes.add_textbox(Inches(0.75), Inches(1.0), Inches(11.8), Inches(1.5))
    title_frame = title_box.text_frame
    title_frame.clear()
    title = title_frame.paragraphs[0]
    title.text = shorten(str(slide_data.get("title") or paper_name), width=82, placeholder="...")
    title.font.bold = True
    title.font.size = Pt(38)
    title.font.color.rgb = RGBColor(15, 23, 42)

    subtitle_box = slide.shapes.add_textbox(Inches(0.8), Inches(2.75), Inches(10.8), Inches(1.3))
    subtitle_frame = subtitle_box.text_frame
    subtitle_frame.word_wrap = True
    subtitle_frame.clear()
    for idx, bullet in enumerate(slide_data.get("bullets", [])[:3]):
        paragraph = subtitle_frame.paragraphs[0] if idx == 0 else subtitle_frame.add_paragraph()
        paragraph.text = str(bullet)
        paragraph.font.size = Pt(22)
        paragraph.font.color.rgb = RGBColor(51, 65, 85)

    tag = slide.shapes.add_textbox(Inches(0.8), Inches(5.8), Inches(5.2), Inches(0.4))
    tag_para = tag.text_frame.paragraphs[0]
    tag_para.text = "Generated from uploaded research paper"
    tag_para.font.size = Pt(13)
    tag_para.font.color.rgb = RGBColor(37, 99, 235)


def _add_bullets(slide, bullets: list[str]):
    card = slide.shapes.add_shape(1, Inches(0.75), Inches(1.32), Inches(11.85), Inches(5.15))
    card.fill.solid()
    card.fill.fore_color.rgb = RGBColor(255, 255, 255)
    card.line.color.rgb = RGBColor(226, 232, 240)

    box = slide.shapes.add_textbox(Inches(1.05), Inches(1.58), Inches(11.1), Inches(4.65))
    frame = box.text_frame
    frame.word_wrap = True
    frame.margin_left = Inches(0.1)
    frame.margin_right = Inches(0.1)
    frame.clear()
    clean_bullets = [shorten(str(b), width=132, placeholder="...") for b in bullets if str(b).strip()]
    if not clean_bullets:
        clean_bullets = ["Review the corresponding paper section."]
    for idx, bullet in enumerate(clean_bullets[:7]):
        paragraph = frame.paragraphs[0] if idx == 0 else frame.add_paragraph()
        paragraph.text = f"- {bullet}"
        paragraph.level = 0
        paragraph.space_after = Pt(9)
        paragraph.font.size = Pt(19)
        paragraph.font.color.rgb = RGBColor(30, 41, 59)


def _add_process(slide, bullets: list[str]):
    steps = [shorten(str(item), width=56, placeholder="...") for item in bullets if str(item).strip()][:5]
    if len(steps) < 3:
        steps = ["Input paper", "Retrieve evidence", "Analyze method", "Generate outputs"]
    left = 0.85
    top = 1.7
    width = 2.25
    gap = 0.22
    for idx, step in enumerate(steps):
        shape = slide.shapes.add_shape(1, Inches(left + idx * (width + gap)), Inches(top), Inches(width), Inches(1.4))
        shape.fill.solid()
        shape.fill.fore_color.rgb = RGBColor(204, 251, 241) if idx % 2 == 0 else RGBColor(219, 234, 254)
        shape.line.color.rgb = RGBColor(20, 184, 166)
        text_frame = shape.text_frame
        text_frame.clear()
        number = text_frame.paragraphs[0]
        number.text = f"{idx + 1}"
        number.font.bold = True
        number.font.size = Pt(18)
        number.font.color.rgb = RGBColor(15, 118, 110)
        detail = text_frame.add_paragraph()
        detail.text = step
        detail.font.size = Pt(15)
        detail.font.color.rgb = RGBColor(15, 23, 42)

    box = slide.shapes.add_textbox(Inches(0.9), Inches(3.8), Inches(11.2), Inches(1.8))
    frame = box.text_frame
    frame.clear()
    paragraph = frame.paragraphs[0]
    paragraph.text = "Explain each stage with reference to the uploaded paper, then connect it to the reported results."
    paragraph.font.size = Pt(20)
    paragraph.font.color.rgb = RGBColor(51, 65, 85)


def _add_visual(slide, asset: PaperVisual):
    frame_shape = slide.shapes.add_shape(1, Inches(0.7), Inches(1.22), Inches(7.9), Inches(5.25))
    frame_shape.fill.solid()
    frame_shape.fill.fore_color.rgb = RGBColor(255, 255, 255)
    frame_shape.line.color.rgb = RGBColor(203, 213, 225)
    image_path = Path(asset.path)
    if image_path.exists():
        slide.shapes.add_picture(str(image_path), Inches(0.9), Inches(1.42), width=Inches(7.5), height=Inches(4.85))

    note_card = slide.shapes.add_shape(1, Inches(8.75), Inches(1.35), Inches(3.78), Inches(5.0))
    note_card.fill.solid()
    note_card.fill.fore_color.rgb = RGBColor(255, 255, 255)
    note_card.line.color.rgb = RGBColor(226, 232, 240)
    caption = slide.shapes.add_textbox(Inches(8.98), Inches(1.62), Inches(3.32), Inches(4.4))
    frame = caption.text_frame
    frame.word_wrap = True
    frame.clear()
    title = frame.paragraphs[0]
    title.text = asset.title
    title.font.bold = True
    title.font.size = Pt(21)
    title.font.color.rgb = RGBColor(15, 23, 42)
    lines = [
        f"Source page: {asset.page}",
        f"Asset type: {asset.kind.replace('_', ' ')}",
        "Use this slide to discuss the figure, architecture, table, graph, or page evidence from the paper.",
    ]
    for line in lines:
        paragraph = frame.add_paragraph()
        paragraph.text = line
        paragraph.space_before = Pt(10)
        paragraph.font.size = Pt(16)
        paragraph.font.color.rgb = RGBColor(51, 65, 85)


def _add_footer(slide, current: int, total: int):
    box = slide.shapes.add_textbox(Inches(0.75), Inches(6.85), Inches(11.8), Inches(0.3))
    paragraph = box.text_frame.paragraphs[0]
    paragraph.text = f"Paper-to-Presentation & Viva Agent  |  {current}/{total}"
    paragraph.alignment = PP_ALIGN.RIGHT
    paragraph.font.size = Pt(10)
    paragraph.font.color.rgb = RGBColor(100, 116, 139)
