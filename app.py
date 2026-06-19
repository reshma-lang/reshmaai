from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import streamlit as st

from services.agents import run_question_answer
from services.deck_builder import build_pptx
from services.export import write_json, write_markdown_report
from services.llm_client import LLMClient
from services.pdf_loader import load_uploaded_paper
from services.rag import PaperRAG
from services.text_processing import extract_references
from services.visual_extractor import extract_pdf_visuals
from services.workflow import run_paper_workflow
from utils.config import get_config


OUTPUT_DIR = Path("outputs")


st.set_page_config(
    page_title="Paper-to-Presentation & Viva Agent",
    layout="wide",
)


def main() -> None:
    inject_theme()
    config = get_config()
    llm = LLMClient(config)

    render_header()

    with st.sidebar:
        st.markdown('<div class="side-title">Agent Control</div>', unsafe_allow_html=True)
        provider_label = config.llm_provider.upper() if llm.available else "LOCAL FALLBACK"
        st.markdown(f'<div class="provider-pill">{provider_label}</div>', unsafe_allow_html=True)
        st.caption("Use Groq or Gemini keys in `.env` for stronger generation.")
        viva_count = st.slider("Viva questions to show", min_value=5, max_value=15, value=12)
        st.markdown("---")
        st.markdown("**Output Pack**")
        st.caption("PowerPoint deck, Markdown report, JSON data, and paper visuals.")

    uploaded = st.file_uploader("Upload research paper", type=["pdf", "txt", "md"])
    if not uploaded:
        show_welcome()
        render_footer()
        return

    try:
        file_bytes = uploaded.getvalue()
        paper = load_uploaded_paper(uploaded.name, file_bytes)
    except ValueError as exc:
        st.error(str(exc))
        return

    if len(paper.text) < 500:
        st.warning("The extracted text is very short. If this is a scanned PDF, run OCR first.")

    render_paper_metrics(paper)

    if st.button("Generate Presentation Pack", type="primary", use_container_width=True):
        generate_pack(paper, file_bytes, llm, config, viva_count)

    if "pack" in st.session_state:
        render_results(st.session_state["pack"], viva_count, llm)

    render_footer()


def inject_theme() -> None:
    st.markdown(
        """
        <style>
        :root {
            --ink: #122033;
            --muted: #5b6b82;
            --line: #d9e2ef;
            --paper: #ffffff;
            --wash: #f5f8fc;
            --blue: #1f5eff;
            --teal: #0f9f95;
            --gold: #d89216;
            --rose: #c84a6a;
        }

        .stApp {
            background:
                radial-gradient(circle at top left, rgba(20, 184, 166, 0.12), transparent 30%),
                radial-gradient(circle at top right, rgba(216, 146, 22, 0.10), transparent 28%),
                linear-gradient(180deg, #f8fbff 0%, #eef7f6 38%, #f8fafc 100%);
            color: var(--ink);
        }

        .block-container {
            padding-top: 1.35rem;
            max-width: 1180px;
        }

        section[data-testid="stSidebar"] {
            background: #0f172a;
            border-right: 1px solid rgba(255,255,255,0.08);
        }

        section[data-testid="stSidebar"] * {
            color: #e5eefb;
        }

        .app-header {
            position: relative;
            overflow: hidden;
            border: 1px solid rgba(15, 159, 149, 0.18);
            background:
                linear-gradient(135deg, rgba(255,255,255,0.96) 0%, rgba(236,253,245,0.92) 48%, rgba(239,246,255,0.95) 100%);
            box-shadow: 0 18px 45px rgba(15, 23, 42, 0.09);
            border-radius: 8px;
            padding: 26px 30px 34px 30px;
            margin-bottom: 18px;
            text-align: center;
        }

        .app-header::before {
            content: "";
            position: absolute;
            top: 0;
            left: 0;
            right: 0;
            height: 7px;
            background: linear-gradient(90deg, #0f9f95 0%, #1f5eff 52%, #d89216 100%);
        }

        .app-header::after {
            content: "";
            position: absolute;
            width: 260px;
            height: 260px;
            right: -92px;
            bottom: -130px;
            background: rgba(15, 159, 149, 0.10);
            border-radius: 50%;
        }

        .header-logo {
            position: relative;
            z-index: 1;
            display: block;
            margin: 0 auto 14px auto;
            width: 150px;
            max-width: 42vw;
            border-radius: 4px;
            box-shadow: 0 10px 28px rgba(15, 23, 42, 0.16);
        }

        .app-title {
            position: relative;
            z-index: 1;
            color: #102033;
            font-size: 36px;
            line-height: 1.05;
            font-weight: 850;
            margin: 0;
            letter-spacing: 0;
        }

        .app-subtitle {
            position: relative;
            z-index: 1;
            color: #475569;
            font-size: 17px;
            line-height: 1.55;
            max-width: 780px;
            margin: 12px auto 0 auto;
        }

        .app-footer {
            text-align: center;
            margin: 30px auto 6px auto;
            padding: 18px;
            border-top: 1px solid var(--line);
            color: #334155;
            font-weight: 750;
        }

        .panel {
            border: 1px solid var(--line);
            background: rgba(255,255,255,0.9);
            border-radius: 8px;
            padding: 18px;
            box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
        }

        .feature-grid {
            display: grid;
            grid-template-columns: repeat(4, minmax(0, 1fr));
            gap: 14px;
            margin-top: 16px;
        }

        .feature-card {
            background: #ffffff;
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 16px;
            min-height: 132px;
            box-shadow: 0 10px 24px rgba(15, 23, 42, 0.05);
        }

        .feature-index {
            width: 30px;
            height: 30px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            color: #ffffff;
            background: var(--blue);
            font-weight: 800;
            margin-bottom: 12px;
        }

        .feature-card:nth-child(2) .feature-index { background: var(--teal); }
        .feature-card:nth-child(3) .feature-index { background: var(--gold); }
        .feature-card:nth-child(4) .feature-index { background: var(--rose); }

        .feature-title {
            font-weight: 800;
            color: var(--ink);
            margin-bottom: 6px;
        }

        .feature-text {
            color: var(--muted);
            font-size: 14px;
            line-height: 1.45;
        }

        .side-title {
            color: #ffffff;
            font-size: 20px;
            font-weight: 850;
            margin: 4px 0 12px 0;
        }

        .provider-pill {
            display: inline-block;
            background: rgba(15, 159, 149, 0.18);
            border: 1px solid rgba(45, 212, 191, 0.4);
            color: #dffcf8;
            border-radius: 999px;
            padding: 8px 12px;
            font-weight: 850;
            margin-bottom: 12px;
        }

        .result-card {
            background: #ffffff;
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 14px 16px;
            margin-bottom: 12px;
        }

        .download-panel {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 14px;
        }

        div[data-testid="stButton"] > button,
        div[data-testid="stDownloadButton"] > button {
            border-radius: 8px;
            border: 1px solid rgba(31, 94, 255, 0.25);
            font-weight: 800;
            min-height: 44px;
            background: #ffffff;
            color: #122033;
            transition: all 0.18s ease;
        }

        div[data-testid="stButton"] > button:hover,
        div[data-testid="stDownloadButton"] > button:hover {
            border-color: rgba(20, 184, 166, 0.72);
            box-shadow: 0 10px 28px rgba(20, 184, 166, 0.14);
            transform: translateY(-1px);
        }

        div[data-testid="stButton"] > button[kind="primary"] {
            background: linear-gradient(135deg, #1f5eff 0%, #0f9f95 100%);
            border: 0;
            color: #ffffff;
        }

        div[data-testid="stFileUploader"] {
            background: #ffffff;
            border: 1px dashed rgba(31, 94, 255, 0.35);
            border-radius: 8px;
            padding: 16px;
            margin-bottom: 16px;
        }

        div[data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 12px 14px;
            box-shadow: 0 8px 22px rgba(15, 23, 42, 0.05);
        }

        div[data-testid="stTabs"] [data-baseweb="tab-list"] {
            gap: 8px;
            border-bottom: 0;
            background: rgba(255, 255, 255, 0.72);
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 8px;
            box-shadow: 0 12px 28px rgba(15, 23, 42, 0.06);
        }

        div[data-testid="stTabs"] [data-baseweb="tab"] {
            height: 42px;
            border-radius: 8px;
            padding: 0 16px;
            color: #334155;
            font-weight: 850;
            background: transparent;
        }

        div[data-testid="stTabs"] [data-baseweb="tab"]:hover {
            background: #e0f2fe;
            color: #0f172a;
        }

        div[data-testid="stTabs"] [aria-selected="true"] {
            background: linear-gradient(135deg, #1f5eff 0%, #0f9f95 100%);
            color: #ffffff;
        }

        div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
            background: transparent;
        }

        div[data-testid="stTextInput"] input,
        div[data-testid="stTextArea"] textarea {
            border-radius: 8px;
            border: 1px solid var(--line);
            background: #ffffff;
        }

        .qa-panel {
            background: #ffffff;
            border: 1px solid var(--line);
            border-radius: 8px;
            padding: 18px;
            box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
            margin-top: 10px;
        }

        @media (max-width: 900px) {
            .feature-grid,
            .download-panel {
                grid-template-columns: 1fr;
            }

            .app-title {
                font-size: 28px;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_header() -> None:
    logo_path = Path("assets/cmrit_logo.png")
    logo_html = f'<img class="header-logo" src="data:image/png;base64,{_image_base64(logo_path)}" alt="CMRIT logo">' if logo_path.exists() else ""
    st.markdown(
        f"""
        <div class="app-header">
            {logo_html}
            <h1 class="app-title">Paper2Viva &ndash; AI Powered Presentation &amp; Viva Assistant</h1>
            <p class="app-subtitle">
                Upload a research paper to generate a structured summary, viva preparation, references, and a Gamma-ready presentation prompt.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def show_welcome() -> None:
    items = [
        ("Summarizer Agent", "Sectioned academic summary using retrieved document context."),
        ("Concept Extractor", "Contributions, methods, results, limitations, and keywords."),
        ("Slide Generator", "Detailed PowerPoint deck with extracted paper visuals."),
        ("Viva Agent", "Likely examiner questions with model answers."),
    ]
    cards = []
    for index, (title, body) in enumerate(items, 1):
        cards.append(
            f"""
            <div class="feature-card">
                <div class="feature-index">{index}</div>
                <div class="feature-title">{title}</div>
                <div class="feature-text">{body}</div>
            </div>
            """
        )
    st.markdown('<div class="feature-grid">' + "".join(cards) + "</div>", unsafe_allow_html=True)


def render_paper_metrics(paper) -> None:
    words = len(paper.text.split())
    col_a, col_b, col_c, col_d = st.columns([1.6, 0.8, 0.8, 0.8])
    col_a.metric("File", paper.file_name)
    col_b.metric("Pages", paper.page_count)
    col_c.metric("Words", f"{words:,}")
    col_d.metric("Status", "Ready")


def generate_pack(paper, file_bytes: bytes, llm: LLMClient, config, viva_count: int) -> None:
    with st.status("Running academic agents...", expanded=True) as status:
        st.session_state.pop("last_answer", None)
        st.write("Indexing the paper with ChromaDB-style retrieval.")
        rag = PaperRAG(paper.text, config.chroma_dir)

        st.write("LangGraph is coordinating the summarizer, concept, slide, and viva agents.")
        result = run_paper_workflow(paper.text[: config.max_context_chars], rag, llm)
        summary = result["summary"]
        concepts = result["concepts"]
        slides = result["slides"]
        viva = result["viva"][:viva_count]
        references = extract_references(paper.text)
        deck_slides = slides + _reference_slide(references)

        slug = _slugify(Path(paper.file_name).stem)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base = OUTPUT_DIR / f"{slug}_{stamp}"

        st.write("Extracting figures and page visuals from the uploaded paper.")
        visual_assets = extract_pdf_visuals(
            paper.file_name,
            file_bytes,
            OUTPUT_DIR / "assets" / f"{slug}_{stamp}",
            max_assets=6,
        )

        pptx_path = build_pptx(
            deck_slides,
            f"{base}_slides.pptx",
            paper_name=paper.file_name,
            visual_assets=visual_assets,
        )
        md_path = write_markdown_report(f"{base}_report.md", paper.file_name, summary, concepts, deck_slides, viva, references)
        json_path = write_json(
            f"{base}_data.json",
            {
                "paper": paper.file_name,
                "summary": summary,
                "concepts": concepts,
                "slides": deck_slides,
                "viva": viva,
                "references": references,
                "visual_assets": [asset.__dict__ for asset in visual_assets],
            },
        )

        st.session_state["pack"] = {
            "summary": summary,
            "concepts": concepts,
            "slides": deck_slides,
            "viva": viva,
            "references": references,
            "visual_assets": visual_assets,
            "paper_name": paper.file_name,
            "paper_text": paper.text[: config.max_context_chars],
            "pptx_path": pptx_path,
            "md_path": md_path,
            "json_path": json_path,
        }
        status.update(label="Presentation pack ready", state="complete")


def render_results(pack: dict, viva_count: int, llm: LLMClient) -> None:
    tabs = st.tabs(["Summary", "Concepts", "Slides", "Viva", "Ask Question", "Gamma Prompt", "References", "Downloads"])

    with tabs[0]:
        for section, text in pack["summary"].items():
            with st.expander(section, expanded=section in {"Abstract", "Conclusion"}):
                st.write(text)

    with tabs[1]:
        concepts = pack["concepts"]
        for key, value in concepts.items():
            with st.container(border=True):
                st.markdown(f"**{key.replace('_', ' ').title()}**")
                if isinstance(value, list):
                    st.write("\n".join(f"- {item}" for item in value))
                else:
                    st.write(value)

    with tabs[2]:
        for idx, slide in enumerate(pack["slides"], 1):
            with st.container(border=True):
                st.markdown(f"**Slide {idx}: {slide.get('title', '')}**")
                st.write("\n".join(f"- {bullet}" for bullet in slide.get("bullets", [])))

    with tabs[3]:
        for idx, qa in enumerate(pack["viva"][:viva_count], 1):
            with st.expander(f"Q{idx}. {qa.get('question', '')}", expanded=idx <= 3):
                st.write(qa.get("answer", ""))

    with tabs[4]:
        with st.container(border=True):
            st.subheader("Ask a question about the uploaded paper")
            st.caption("Ask about the paper overview, methodology, results, limitations, datasets, metrics, or viva points.")

            sample_col_a, sample_col_b, sample_col_c = st.columns(3)
            with sample_col_a:
                if st.button("Paper overview", use_container_width=True):
                    st.session_state["paper_question"] = "What is this paper about?"
            with sample_col_b:
                if st.button("Methodology", use_container_width=True):
                    st.session_state["paper_question"] = "What methodology does this paper use?"
            with sample_col_c:
                if st.button("Results", use_container_width=True):
                    st.session_state["paper_question"] = "What are the main results of this paper?"

            question = st.text_input(
                "Question",
                placeholder="Example: What is this paper about?",
                key="paper_question",
            )

            if st.button("Get Answer", type="primary", use_container_width=True):
                if not question.strip():
                    st.warning("Please enter a question.")
                    st.session_state.pop("last_answer", None)
                else:
                    st.session_state.pop("last_answer", None)
                    with st.spinner("Searching the paper and preparing an answer..."):
                        st.session_state["last_answer"] = run_question_answer(
                            question,
                            pack.get("paper_text", ""),
                            pack["summary"],
                            pack["concepts"],
                            llm,
                        )
            if st.session_state.get("last_answer"):
                st.markdown("**Answer**")
                st.write(st.session_state["last_answer"])

    with tabs[5]:
        gamma_prompt = build_gamma_prompt(pack)
        st.subheader("Copy-ready Gamma prompt")
        st.caption("Paste this prompt into Gamma AI to generate a more designed presentation.")
        st.text_area("Gamma prompt", gamma_prompt, height=520)
        st.download_button(
            "Download Gamma Prompt",
            data=gamma_prompt.encode("utf-8"),
            file_name=f"{_slugify(pack.get('paper_name', 'paper'))}_gamma_prompt.txt",
            mime="text/plain",
            use_container_width=True,
        )

    with tabs[6]:
        st.subheader("References")
        references = pack.get("references", [])
        if references:
            for index, reference in enumerate(references, 1):
                st.write(f"{index}. {reference}")
        else:
            st.info("No clear References or Bibliography section was detected in the extracted paper text.")

    with tabs[7]:
        col_a, col_b, col_c = st.columns(3)
        with col_a:
            st.download_button(
                "Download PowerPoint",
                data=pack["pptx_path"].read_bytes(),
                file_name=pack["pptx_path"].name,
                mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
                use_container_width=True,
            )
        with col_b:
            st.download_button(
                "Download Report",
                data=pack["md_path"].read_bytes(),
                file_name=pack["md_path"].name,
                mime="text/markdown",
                use_container_width=True,
            )
        with col_c:
            st.download_button(
                "Download JSON",
                data=pack["json_path"].read_bytes(),
                file_name=pack["json_path"].name,
                mime="application/json",
                use_container_width=True,
            )


def build_gamma_prompt(pack: dict) -> str:
    concepts = pack.get("concepts", {})
    slides = pack.get("slides", [])
    summary = pack.get("summary", {})
    references = pack.get("references", [])
    paper_name = pack.get("paper_name", "Uploaded research paper")

    slide_lines = []
    for index, slide in enumerate(slides, 1):
        bullets = slide.get("bullets", [])
        bullet_text = "\n".join(f"   - {bullet}" for bullet in bullets[:6])
        notes = slide.get("speaker_notes", "")
        slide_lines.append(f"{index}. {slide.get('title', f'Slide {index}')}\n{bullet_text}\n   Speaker note: {notes}")

    summary_text = "\n".join(f"- {section}: {text}" for section, text in summary.items())
    concept_lines = []
    for key, value in concepts.items():
        if isinstance(value, list):
            value_text = "; ".join(str(item) for item in value)
        else:
            value_text = str(value)
        concept_lines.append(f"- {key.replace('_', ' ').title()}: {value_text}")

    return f"""Create a beautiful, detailed academic research presentation in Gamma.

Presentation title:
{concepts.get("title_hint") or paper_name}

Audience:
College faculty, project evaluators, viva examiners, and students.

Design style:
Use a modern academic design with a clean white background, deep navy headings, teal accents, readable spacing, and strong visual hierarchy. Avoid a plain bullet-only deck. Use section dividers, process diagrams, comparison layouts, result highlight cards, and visual evidence placeholders where useful.

Important rules:
- Use only the content provided below.
- Do not invent datasets, metrics, results, authors, or claims.
- If content is missing, write "Not clearly specified in the extracted paper text."
- Keep each slide concise but detailed enough for a viva presentation.
- Add speaker notes for each slide.
- Include placeholders for figures/tables from the uploaded paper where relevant.

Paper file:
{paper_name}

Structured summary:
{summary_text}

Extracted concepts:
{chr(10).join(concept_lines)}

References:
{chr(10).join(f"- {reference}" for reference in references[:12]) if references else "- No clear reference section detected in extracted paper text."}

Required slide structure:
{chr(10).join(slide_lines)}

Final output requirements:
- 12 to 14 slides.
- Professional academic PPT style.
- Include a title slide, agenda, problem statement, research gap, objectives, methodology, workflow or architecture, dataset or materials, evaluation metrics, results, limitations, conclusion, future work, and viva preparation.
- Use icons, diagrams, and clean visual layouts where Gamma can generate them.
"""


def render_footer() -> None:
    st.markdown(
        """
        <div class="app-footer">
            Department of Computer Science and Engineering<br>
            CMR Institute of Technology, Bangalore.
        </div>
        """,
        unsafe_allow_html=True,
    )


def _image_base64(path: Path) -> str:
    import base64

    return base64.b64encode(path.read_bytes()).decode("ascii")


def _reference_slide(references: list[str]) -> list[dict]:
    if not references:
        return []
    return [
        {
            "title": "References",
            "bullets": references[:6],
            "speaker_notes": "Mention that these references are extracted from the uploaded paper's reference section.",
        }
    ]


def _slugify(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value).strip("-").lower()
    return value or "paper"


if __name__ == "__main__":
    main()
