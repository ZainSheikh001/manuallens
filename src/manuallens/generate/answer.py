"""Question -> retrieved pages -> cited answer, or a refusal.

Refusal happens in three places, cheapest first:
1. retrieval: the top dense/visual score is below REFUSAL_THRESHOLD (no LLM call);
2. the model says the pages do not support an answer (`supported: false`);
3. validation: the model cites no page it was actually shown, or states numbers uncited.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, ValidationError

from manuallens.generate.llm import LLMClient, Usage
from manuallens.retrieve.types import PageRetriever, RetrievedPage

SAFETY_NOTICE = (
    "Check every value against the cited manual page before working on equipment. "
    "Disconnect power before servicing; refrigerant and high-voltage work needs a qualified "
    "technician."
)

REFUSAL_TEXT = "I can't answer that from the manuals I have."


class Citation(BaseModel):
    manual_id: str
    page_number: int


class LLMAnswer(BaseModel):
    answer: str
    supported: bool
    citations: list[Citation]


ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "supported": {"type": "boolean"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "manual_id": {"type": "string"},
                    "page_number": {"type": "integer"},
                },
                "required": ["manual_id", "page_number"],
            },
        },
    },
    "required": ["answer", "supported", "citations"],
}

PROMPT = """You answer questions about appliance service and owner's manuals.
You are shown {n} manual page images. They are, in order:
{page_list}

Question: {question}

Rules:
- Use ONLY what these pages show. Do not use outside knowledge.
- Every claim, and every number with its unit, must be followed by its source in the form
  [manual_id p<page_number>], using the labels above.
- If the pages do not contain the answer, set "supported" to false and say briefly what is
  missing. Never guess a value.
- Keep the answer short and practical. Copy numbers exactly as printed, with units.
- "citations" lists every page you used.
Return JSON matching the schema."""

_NUMBER = re.compile(r"\d")
_INLINE_CITE = re.compile(r"\[([a-z0-9_]+) p(\d+)\]")


@dataclass
class Answer:
    status: Literal["answered", "refused"]
    answer: str
    citations: list[Citation]
    pages: list[RetrievedPage]
    refusal_reason: str | None = None
    usage: Usage = field(default_factory=Usage)
    timings_ms: dict[str, float] = field(default_factory=dict)
    model: str | None = None
    cached: bool = False


def build_prompt(question: str, pages: Sequence[RetrievedPage], models: dict[str, str]) -> str:
    page_list = "\n".join(
        f"{i}. [{p.manual_id} p{p.page_number}] ({models.get(p.manual_id, p.manual_id)})"
        for i, p in enumerate(pages, start=1)
    )
    return PROMPT.format(n=len(pages), page_list=page_list, question=question.strip())


def validate(raw: LLMAnswer, shown: Sequence[RetrievedPage]) -> tuple[list[Citation], str | None]:
    """Keep citations to pages the model was shown; reject uncited answers and uncited numbers."""
    allowed = {p.key for p in shown}
    cites = [c for c in raw.citations if (c.manual_id, c.page_number) in allowed]
    inline = {(m, int(p)) for m, p in _INLINE_CITE.findall(raw.answer)}
    cites += [Citation(manual_id=m, page_number=p) for m, p in sorted(inline & allowed)]
    cites = list({(c.manual_id, c.page_number): c for c in cites}.values())
    if not cites:
        return [], "answer cited no page it was shown"
    if _NUMBER.search(_INLINE_CITE.sub("", raw.answer)) and not inline & allowed:
        return [], "answer states numbers without an inline page citation"
    return cites, None


class AnswerService:
    def __init__(
        self,
        retriever: PageRetriever,
        llm: LLMClient,
        load_page_png: Callable[[str, int], bytes],
        manual_models: dict[str, str],
        refusal_threshold: float = 0.0,
        top_n: int = 3,
    ) -> None:
        self.retriever = retriever
        self.llm = llm
        self.load_page_png = load_page_png
        self.manual_models = manual_models
        self.refusal_threshold = refusal_threshold
        self.top_n = top_n

    def _gate_score(self, pages: Sequence[RetrievedPage]) -> float | None:
        dense = getattr(self.retriever, "last_dense", None)  # hybrid: gate on the dense side
        source = dense if dense is not None else pages
        return source[0].score if source else None

    def answer(self, question: str, manual_id: str | None = None) -> Answer:
        t0 = time.perf_counter()
        pages = self.retriever.search(question, top_k=max(self.top_n, 5), manual_id=manual_id)
        timings = {"retrieve": (time.perf_counter() - t0) * 1000}
        top = self._gate_score(pages)
        if top is None or top < self.refusal_threshold:
            return Answer(
                "refused",
                REFUSAL_TEXT,
                [],
                pages,
                "retrieval score below threshold",
                timings_ms=timings,
            )

        shown = pages[: self.top_n]
        images = [self.load_page_png(p.manual_id, p.page_number) for p in shown]
        prompt = build_prompt(question, shown, self.manual_models)
        t1 = time.perf_counter()
        result = self.llm.generate(prompt, images, ANSWER_SCHEMA)
        timings["generate"] = (time.perf_counter() - t1) * 1000
        timings["total"] = (time.perf_counter() - t0) * 1000
        common = {
            "usage": result.usage,
            "timings_ms": timings,
            "model": result.model,
            "cached": result.cached,
        }
        try:
            raw = LLMAnswer.model_validate(json.loads(result.text))
        except (json.JSONDecodeError, ValidationError):
            return Answer(
                "refused", REFUSAL_TEXT, [], pages, "model returned invalid JSON", **common
            )
        if not raw.supported:
            return Answer(
                "refused",
                raw.answer or REFUSAL_TEXT,
                [],
                pages,
                "model found no support in the pages",
                **common,
            )
        cites, problem = validate(raw, shown)
        if problem:
            return Answer("refused", REFUSAL_TEXT, [], pages, problem, **common)
        return Answer("answered", raw.answer, cites, pages, **common)
