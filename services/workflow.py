from __future__ import annotations

from typing import Any, TypedDict

from services.agents import (
    run_concept_extractor,
    run_slide_generator,
    run_summarizer,
    run_viva_agent,
)
from services.llm_client import LLMClient
from services.rag import PaperRAG


class WorkflowState(TypedDict, total=False):
    text: str
    rag: PaperRAG
    llm: LLMClient
    summary: dict[str, str]
    concepts: dict[str, Any]
    slides: list[dict[str, Any]]
    viva: list[dict[str, str]]


def run_paper_workflow(text: str, rag: PaperRAG, llm: LLMClient) -> WorkflowState:
    state: WorkflowState = {"text": text, "rag": rag, "llm": llm}
    try:
        from langgraph.graph import END, StateGraph

        graph = StateGraph(WorkflowState)
        graph.add_node("summarizer", _summarizer_node)
        graph.add_node("concept_extractor", _concept_node)
        graph.add_node("slide_generator", _slide_node)
        graph.add_node("viva_agent", _viva_node)
        graph.set_entry_point("summarizer")
        graph.add_edge("summarizer", "concept_extractor")
        graph.add_edge("concept_extractor", "slide_generator")
        graph.add_edge("slide_generator", "viva_agent")
        graph.add_edge("viva_agent", END)
        return graph.compile().invoke(state)
    except Exception:
        state.update(_summarizer_node(state))
        state.update(_concept_node(state))
        state.update(_slide_node(state))
        state.update(_viva_node(state))
        return state


def _summarizer_node(state: WorkflowState) -> WorkflowState:
    return {"summary": run_summarizer(state["text"], state["rag"], state["llm"])}


def _concept_node(state: WorkflowState) -> WorkflowState:
    return {"concepts": run_concept_extractor(state["text"], state["rag"], state["llm"])}


def _slide_node(state: WorkflowState) -> WorkflowState:
    return {"slides": run_slide_generator(state["summary"], state["concepts"], state["llm"])}


def _viva_node(state: WorkflowState) -> WorkflowState:
    return {"viva": run_viva_agent(state["summary"], state["concepts"], state["llm"])}
