"""LangGraph definition of the RAG pipeline.

    classify --(small talk)--> small_talk --------------------------------> END
        |
        +--(question)--> rewrite --> retrieve --> grade --(no context, retries left)--> reformulate --+
                                         ^                |                                         |
                                         +----------------+-----------------------------------------+
                                                          |
                                              (context found / out of retries)
                                                          v
                                       no_context -> END   or   generate -> validate -> END

Nodes only orchestrate: retrieval, generation and the citation helpers are injected through
`GraphDeps`, so `rag.ask()` can pass its own (patchable) functions and tests need no network.
"""
from dataclasses import dataclass
from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph
from app.services.usage import call_kind


class RAGState(TypedDict, total=False):
    question: str  # what the user typed
    history: list[dict]  # previous messages [{"role", "content"}]
    search_query: str  # standalone query used for retrieval (rewritten/reformulated)
    chunks: list  # retrieved chunks (RetrievedChunk)
    used_chunks: list  # chunks actually placed in the prompt (numbering [1], [2], ...)
    attempts: int  # retrieval attempts so far
    answer: str
    citations: list
    small_talk: bool


@dataclass
class GraphDeps:
    """Everything the graph needs from the outside world."""

    retrieve: Callable[[str], list]  # search_query -> chunks
    generate: Callable[[str, str], str]  # (system_prompt, user_prompt) -> text
    is_small_talk: Callable[[str], bool]
    build_context: Callable[[list], tuple[str, list]]
    build_history_block: Callable[[list[dict]], str]
    clean_citations: Callable[[str, int], str]
    extract_refs: Callable[[str], set]
    validate_citations: Callable[[set, list], list]
    system_prompt: str
    conversational_prompt: str
    no_context_answer: str
    max_attempts: int = 2


REWRITE_PROMPT = (
    "You rewrite follow-up questions into standalone search queries. Using the conversation, "
    "return ONE line: the user's latest question rewritten so it can be understood without the "
    "conversation (resolve pronouns and references). Do not answer it. Do not add quotes or labels. "
    "If it is already standalone, return it unchanged."
)

REFORMULATE_PROMPT = (
    "The previous search found no relevant passages. Return ONE line: an alternative search query "
    "for the same information need, using different keywords or synonyms. Return only the query."
)


def _one_line(text: str, fallback: str) -> str:
    line = (text or "").strip().splitlines()[0].strip().strip('"') if (text or "").strip() else ""
    return line[:500] or fallback


def build_rag_graph(deps: GraphDeps):
    def classify(state: RAGState) -> dict:
        return {"small_talk": deps.is_small_talk(state["question"])}

    def small_talk(state: RAGState) -> dict:
        parts = []
        if state.get("history"):
            parts.append(deps.build_history_block(state["history"]))
        parts.append(f"User message: {state['question']}")
        with call_kind("small_talk"):
            answer = deps.generate(deps.conversational_prompt, "\n".join(parts))
        return {"answer": answer, "citations": [], "chunks": []}

    def rewrite(state: RAGState) -> dict:
        question = state["question"]
        if not state.get("history"):
            return {"search_query": question, "attempts": 0}
        prompt = f"{deps.build_history_block(state['history'])}\nLatest question: {question}"
        with call_kind("rewrite"):
            rewritten = deps.generate(REWRITE_PROMPT, prompt)
        return {"search_query": _one_line(rewritten, question), "attempts": 0}

    def retrieve(state: RAGState) -> dict:
        return {
            "chunks": deps.retrieve(state["search_query"]),
            "attempts": state.get("attempts", 0) + 1,
        }

    def reformulate(state: RAGState) -> dict:
        with call_kind("reformulate"):
            alt = deps.generate(
                REFORMULATE_PROMPT,
                f"Original question: {state['question']}\nPrevious query: {state['search_query']}",
            )
        return {"search_query": _one_line(alt, state["search_query"])}

    def after_grade(state: RAGState) -> str:
        if state.get("chunks"):
            return "generate"
        if state.get("attempts", 0) < deps.max_attempts:
            return "reformulate"
        return "no_context"

    def no_context(state: RAGState) -> dict:
        return {"answer": deps.no_context_answer, "citations": [], "chunks": []}

    def generate(state: RAGState) -> dict:
        context_text, used = deps.build_context(state["chunks"])
        parts = []
        if state.get("history"):
            parts.append(deps.build_history_block(state["history"]))
        parts.append(f"Context:\n{context_text}")
        parts.append(f"Question: {state['question']}")
        with call_kind("chat"):
            raw = deps.generate(deps.system_prompt, "\n".join(parts))
        return {"answer": raw, "used_chunks": used}

    def validate(state: RAGState) -> dict:
        used = state.get("used_chunks", [])
        answer = deps.clean_citations(state["answer"], len(used))
        citations = deps.validate_citations(deps.extract_refs(answer), used)
        return {"answer": answer, "citations": citations}

    graph = StateGraph(RAGState)
    graph.add_node("classify", classify)
    graph.add_node("small_talk", small_talk)
    graph.add_node("rewrite", rewrite)
    graph.add_node("retrieve", retrieve)
    graph.add_node("reformulate", reformulate)
    graph.add_node("no_context", no_context)
    graph.add_node("generate", generate)
    graph.add_node("validate", validate)

    graph.add_edge(START, "classify")
    graph.add_conditional_edges(
        "classify", lambda s: "small_talk" if s.get("small_talk") else "rewrite",
        {"small_talk": "small_talk", "rewrite": "rewrite"},
    )
    graph.add_edge("small_talk", END)
    graph.add_edge("rewrite", "retrieve")
    graph.add_conditional_edges(
        "retrieve", after_grade,
        {"generate": "generate", "reformulate": "reformulate", "no_context": "no_context"},
    )
    graph.add_edge("reformulate", "retrieve")
    graph.add_edge("no_context", END)
    graph.add_edge("generate", "validate")
    graph.add_edge("validate", END)
    return graph.compile()
