from __future__ import annotations

import json
import re
from typing import Any

from services.llm_client import LLMClient
from services.rag import PaperRAG
from services.text_processing import extract_section_context, extractive_summary, top_keywords


SUMMARY_SECTIONS = ["Abstract", "Introduction", "Methodology", "Results", "Conclusion"]


def run_summarizer(text: str, rag: PaperRAG, llm: LLMClient) -> dict[str, str]:
    summary = {}
    for section in SUMMARY_SECTIONS:
        context = rag.context(section, k=4) or extract_section_context(text, section)
        fallback = extractive_summary(context, sentences=4)
        prompt = f"""
You are the Summarizer Agent. Write a concise academic summary for the {section} section.
Use only the context below. Do not invent content. If the section is not clearly present, say "Not clearly specified in the extracted paper text."
Write 4 to 6 factual sentences and mention page numbers if visible in the context.

Context:
{context}
"""
        summary[section] = llm.generate(prompt, fallback=fallback).text
    return summary


def run_concept_extractor(text: str, rag: PaperRAG, llm: LLMClient) -> dict[str, Any]:
    context = "\n\n".join(
        [
            rag.context("paper title abstract main problem objective contribution", k=5),
            rag.context("methodology proposed method architecture algorithm framework model workflow", k=5),
            rag.context("dataset experimental setup evaluation metrics baseline comparison", k=5),
            rag.context("results accuracy precision recall f1 performance table figure discussion", k=5),
            rag.context("limitations conclusion future work", k=4),
        ]
    )
    keywords = top_keywords(text, 14)
    fallback = {
        "title_hint": "Research Paper Analysis",
        "keywords": keywords,
        "problem_statement": "Not clearly specified in the extracted paper text.",
        "objectives": ["Not clearly specified in the extracted paper text."],
        "contributions": [f"Discusses {kw}" for kw in keywords[:4]],
        "methodology_steps": keywords[4:9] or keywords[:5],
        "dataset_or_materials": ["Not clearly specified in the extracted paper text."],
        "evaluation_metrics": ["Not clearly specified in the extracted paper text."],
        "numerical_results": ["Not clearly specified in the extracted paper text."],
        "figures_or_tables": ["Use extracted paper visuals where available."],
        "results": ["Main results should be verified from the paper's evaluation section."],
        "limitations": ["Limited details detected automatically; review the source paper."],
        "future_work": ["Not clearly specified in the extracted paper text."],
    }
    prompt = f"""
You are the Concept-Extractor Agent for a research-paper-to-PPT system.
Return strict JSON with these keys:
title_hint, keywords, problem_statement, objectives, contributions, methodology_steps,
dataset_or_materials, evaluation_metrics, numerical_results, figures_or_tables, results,
limitations, future_work.

Rules:
- Use only the provided context.
- Do not invent dataset names, numbers, metrics, or results.
- Preserve exact numeric values when present.
- Add page references when visible, for example "(p. 4)".
- If information is missing, write "Not clearly specified in the extracted paper text."
- Keep each list item presentation-ready and specific.

Context:
{context}
"""
    raw = llm.generate(prompt, fallback=json.dumps(fallback)).text
    return _json_or_fallback(raw, fallback)


def run_slide_generator(summary: dict[str, str], concepts: dict[str, Any], llm: LLMClient) -> list[dict[str, Any]]:
    fallback = _fallback_slides(summary, concepts)
    prompt = f"""
You are the Slide-Generator Agent. Create 12 to 14 presentation slides as strict JSON.
Return a list of objects with "title", "bullets", and optional "speaker_notes".
Create a detailed, structured academic research presentation. Include:
- title / paper overview
- agenda
- problem background
- research gap
- objectives
- proposed method
- architecture or workflow
- experiment / dataset / evaluation setup
- results and discussion
- limitations
- conclusion and future work
- viva preparation
Rules:
- Use only facts present in the summary and concepts.
- Do not add fake metrics, datasets, methods, or conclusions.
- If a fact is missing, make the slide say "Not clearly specified in the extracted paper text."
- Keep bullets specific and suitable for academic slides.
- Include page references when provided.
- Speaker notes should help a student explain the slide in viva.

Summary:
{json.dumps(summary, indent=2)}

Concepts:
{json.dumps(concepts, indent=2)}
"""
    raw = llm.generate(prompt, fallback=json.dumps(fallback)).text
    slides = _json_or_fallback(raw, fallback)
    return slides if isinstance(slides, list) else fallback


def run_viva_agent(summary: dict[str, str], concepts: dict[str, Any], llm: LLMClient) -> list[dict[str, str]]:
    fallback = _fallback_viva(summary, concepts)
    prompt = f"""
You are the Viva Agent. Generate 12 likely examiner questions with model answers.
Return strict JSON as a list of objects with "question" and "answer".
Mix conceptual, methodology, result, limitation, and defense questions.
Use only the supplied summary and concepts; do not invent paper-specific facts.

Summary:
{json.dumps(summary, indent=2)}

Concepts:
{json.dumps(concepts, indent=2)}
"""
    raw = llm.generate(prompt, fallback=json.dumps(fallback)).text
    questions = _json_or_fallback(raw, fallback)
    return questions if isinstance(questions, list) else fallback


def run_question_answer(
    question: str,
    paper_text: str,
    summary: dict[str, str],
    concepts: dict[str, Any],
    llm: LLMClient,
) -> str:
    context = _question_context(question, paper_text)
    fallback = _local_question_answer(question, context, summary, concepts)
    prompt = f"""
You are an academic paper assistant. Answer the user's question using only the provided paper context,
summary, and extracted concepts.

Rules:
- Do not invent facts.
- If the answer is not clearly present, say that it is not clearly specified.
- Mention page references if visible.
- Keep the answer clear enough for viva preparation.

Question:
{question}

Relevant paper context:
{context}

Structured summary:
{json.dumps(summary, indent=2)}

Extracted concepts:
{json.dumps(concepts, indent=2)}
"""
    return llm.generate(prompt, fallback=fallback).text


def _json_or_fallback(raw: str, fallback):
    try:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            cleaned = cleaned.replace("json\n", "", 1).replace("JSON\n", "", 1)
        start = min([idx for idx in [cleaned.find("{"), cleaned.find("[")] if idx >= 0] or [0])
        return json.loads(cleaned[start:])
    except Exception:
        return fallback


def _fallback_slides(summary: dict[str, str], concepts: dict[str, Any]) -> list[dict[str, Any]]:
    title = concepts.get("title_hint") or "Research Paper Presentation"
    return [
        {"title": title, "bullets": ["Paper overview", "Motivation and research gap", "Method, findings, and viva readiness"], "speaker_notes": "Introduce the paper title, authors if available, and the presentation objective."},
        {"title": "Presentation Roadmap", "bullets": ["Background and problem statement", "Research objectives and contributions", "Methodology and workflow", "Results, limitations, and future scope"], "speaker_notes": "Briefly tell the audience how the talk is organized."},
        {"title": "Background and Motivation", "bullets": _split_bullets(summary.get("Introduction", ""), 5), "speaker_notes": "Explain why this research topic matters and what practical or academic need it addresses."},
        {"title": "Research Gap", "bullets": concepts.get("limitations", [])[:3] + concepts.get("contributions", [])[:2], "speaker_notes": "Connect the gap with the paper's claimed contribution."},
        {"title": "Problem Statement", "bullets": [concepts.get("problem_statement", "Not clearly specified in the extracted paper text.")], "speaker_notes": "Explain the exact problem the paper tries to solve."},
        {"title": "Research Objectives", "bullets": concepts.get("objectives", [])[:5], "speaker_notes": "State the objectives as measurable or defensible research goals."},
        {"title": "Proposed Methodology", "bullets": concepts.get("methodology_steps", concepts.get("methods", []))[:6], "speaker_notes": "Walk through the method step by step and explain why it was chosen."},
        {"title": "System / Experimental Workflow", "bullets": ["Input preparation and preprocessing", "Core model or algorithmic processing", "Evaluation or comparison stage", "Output interpretation and discussion"], "speaker_notes": "Use this slide to explain the flow from input to final result."},
        {"title": "Dataset / Materials", "bullets": concepts.get("dataset_or_materials", [])[:5], "speaker_notes": "Describe the data, materials, or experimental inputs used in the paper."},
        {"title": "Evaluation Metrics", "bullets": concepts.get("evaluation_metrics", [])[:5], "speaker_notes": "Explain how the paper measures success."},
        {"title": "Key Contributions", "bullets": concepts.get("contributions", [])[:6], "speaker_notes": "Highlight what is new, useful, or better than previous work."},
        {"title": "Quantitative Results", "bullets": concepts.get("numerical_results", concepts.get("results", []))[:6], "speaker_notes": "Explain the strongest numerical evidence and what it means."},
        {"title": "Results and Discussion", "bullets": concepts.get("results", [])[:6], "speaker_notes": "Explain the strongest evidence and what the results mean."},
        {"title": "Limitations", "bullets": concepts.get("limitations", [])[:5], "speaker_notes": "Be honest about assumptions, dataset limits, and evaluation scope."},
        {"title": "Conclusion and Future Scope", "bullets": _split_bullets(summary.get("Conclusion", ""), 3) + concepts.get("future_work", [])[:2], "speaker_notes": "Close with the main takeaway and possible extensions."},
        {"title": "Viva Readiness", "bullets": ["Explain the research problem clearly", "Defend the methodology choice", "Discuss results with evidence", "Acknowledge limitations and future work"], "speaker_notes": "Prepare to answer why, how, what evidence, and what next."},
    ]


def _fallback_viva(summary: dict[str, str], concepts: dict[str, Any]) -> list[dict[str, str]]:
    keywords = concepts.get("keywords", [])[:5]
    base = [
        ("What is the main problem addressed by this paper?", summary.get("Introduction", "")[:600]),
        ("What are the key contributions?", "; ".join(concepts.get("contributions", []))[:600]),
        ("Why is the proposed methodology suitable?", "; ".join(concepts.get("methods", []))[:600]),
        ("What results support the claims?", "; ".join(concepts.get("results", []))[:600]),
        ("What are the limitations of the work?", "; ".join(concepts.get("limitations", []))[:600]),
    ]
    for keyword in keywords:
        base.append((f"How does {keyword} relate to the paper?", f"{keyword} is one of the recurring concepts identified in the paper and should be linked to the method, contribution, or result during the viva."))
    base.extend([
        ("How could this work be improved?", "Discuss stronger datasets, broader evaluation, clearer ablation studies, and practical deployment constraints."),
        ("What future work follows from this paper?", summary.get("Conclusion", "")[:600]),
    ])
    return [{"question": q, "answer": a or "Answer using the relevant section of the paper."} for q, a in base[:12]]


def _split_bullets(text: str, limit: int) -> list[str]:
    sentences = [part.strip() for part in text.replace("\n", " ").split(".") if len(part.strip()) > 20]
    return sentences[:limit] or ["Review the uploaded paper for details."]


def _question_context(question: str, paper_text: str, max_chars: int = 9000) -> str:
    words = set(re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", question.lower()))
    source_words = paper_text.split()
    chunks = [" ".join(source_words[start : start + 240]) for start in range(0, len(source_words), 180)]
    scored = []
    for index, chunk in enumerate(chunks):
        terms = set(re.findall(r"[A-Za-z][A-Za-z0-9\-]{2,}", chunk.lower()))
        scored.append((len(words & terms) + 1 / (index + 1), chunk))
    selected = [chunk for _, chunk in sorted(scored, reverse=True)[:6]]
    return "\n\n---\n\n".join(selected)[:max_chars]


def _local_question_answer(
    question: str,
    context: str,
    summary: dict[str, str],
    concepts: dict[str, Any],
) -> str:
    question_lower = question.lower()
    about_terms = {"about", "overview", "summary", "main idea", "paper", "topic"}
    method_terms = {"method", "methodology", "approach", "workflow", "algorithm", "model"}
    result_terms = {"result", "performance", "accuracy", "evaluation", "metric", "experiment"}
    limitation_terms = {"limitation", "future", "scope", "drawback"}
    contribution_terms = {"contribution", "novel", "objective", "problem"}

    if any(term in question_lower for term in about_terms):
        return _answer_overview(summary, concepts)
    if any(term in question_lower for term in method_terms):
        return _answer_from_concepts("Methodology", concepts.get("methodology_steps", []), summary.get("Methodology", ""), context)
    if any(term in question_lower for term in result_terms):
        values = concepts.get("numerical_results", []) + concepts.get("results", [])
        return _answer_from_concepts("Results", values, summary.get("Results", ""), context)
    if any(term in question_lower for term in limitation_terms):
        values = concepts.get("limitations", []) + concepts.get("future_work", [])
        return _answer_from_concepts("Limitations and future work", values, summary.get("Conclusion", ""), context)
    if any(term in question_lower for term in contribution_terms):
        values = concepts.get("objectives", []) + concepts.get("contributions", [])
        return _answer_from_concepts("Problem, objectives, and contributions", values, summary.get("Introduction", ""), context)
    return _answer_from_context(context, summary)


def _answer_overview(summary: dict[str, str], concepts: dict[str, Any]) -> str:
    title = concepts.get("title_hint", "the uploaded paper")
    problem = concepts.get("problem_statement", "")
    contributions = _clean_items(concepts.get("contributions", []), limit=3)
    method = _clean_items(concepts.get("methodology_steps", []), limit=3)
    results = _clean_items(concepts.get("results", []), limit=2)
    abstract = summary.get("Abstract", "")
    intro = summary.get("Introduction", "")

    lines = [f"This paper is about **{title}**."]
    if problem and "not clearly specified" not in problem.lower():
        lines.append(f"The main problem addressed is: {problem}")
    elif abstract:
        lines.append(abstract)
    elif intro:
        lines.append(intro)
    if contributions:
        lines.append("Key contributions include: " + "; ".join(contributions) + ".")
    if method:
        lines.append("The paper's method involves: " + "; ".join(method) + ".")
    if results:
        lines.append("The reported result/discussion points include: " + "; ".join(results) + ".")
    return "\n\n".join(lines)


def _answer_from_concepts(title: str, items: list[Any], summary_text: str, context: str) -> str:
    clean = _clean_items(items, limit=6)
    lines = [f"**{title}:**"]
    if clean:
        lines.extend(f"- {item}" for item in clean)
    elif summary_text and "not clearly specified" not in summary_text.lower():
        lines.append(summary_text)
    else:
        return _answer_from_context(context, {})
    return "\n".join(lines)


def _answer_from_context(context: str, summary: dict[str, str]) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", context)
    useful = [sentence.strip() for sentence in sentences if len(sentence.strip()) > 45][:5]
    if useful:
        return "Based on the extracted paper text:\n\n" + "\n".join(f"- {sentence}" for sentence in useful)
    useful_summary = [value for value in summary.values() if value and "not clearly specified" not in value.lower()]
    if useful_summary:
        return "Based on the generated summary:\n\n" + useful_summary[0]
    return "This answer is not clearly specified in the extracted paper text."


def _clean_items(items: list[Any], limit: int = 5) -> list[str]:
    cleaned = []
    for item in items:
        text = str(item).strip()
        if not text or "not clearly specified" in text.lower():
            continue
        cleaned.append(text)
    return cleaned[:limit]
