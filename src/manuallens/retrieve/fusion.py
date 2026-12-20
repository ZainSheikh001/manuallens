"""Query routing and reciprocal rank fusion."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Literal

from manuallens.retrieve.types import PageRetriever, RetrievedPage

QueryKind = Literal["text", "error_code"]

# PRD: a bare code such as "E7", "dE1", "U4", "F21" or "5E", or a question containing one.
# A code is 1-3 letters then digits (optionally hyphenated), or digits then letters ("5E").
_BARE_CODE = re.compile(r"^\s*([A-Za-z]{0,3}-?\d{1,4}[A-Za-z]?|\d{1,2}[A-Za-z]{1,2})\s*$")
# After a trigger word: letters+digits ("F8", "dE1"), digits+letters ("5E"), or an
# all-caps letter code ("OE", "UE") - the last is case-sensitive so ordinary words don't match.
_CODE_IN_TEXT = re.compile(
    r"\b(?i:error|code|fault|shows?|displays?|blinks?|flashing)\b[^.?!]{0,40}?"
    r"\b([A-Za-z]{1,3}\d{1,3}|\d{1,2}[A-Za-z]{1,2}|[A-Z]{2,3}|[a-z][A-Z]\d?)\b"
)
_CODE_SHAPE = re.compile(r"\b(?=[A-Za-z]*\d)(?=\d*[A-Za-z])[A-Za-z]{1,2}\d{1,2}\b")


def route(query: str) -> QueryKind:
    """Classify a text query. Photos are routed by input type before this is called."""
    if _BARE_CODE.match(query) or _CODE_IN_TEXT.search(query):
        return "error_code"
    if re.search(r"\b(error|code|fault)\b", query, re.IGNORECASE) and _CODE_SHAPE.search(query):
        return "error_code"
    return "text"


def rrf(
    rankings: Sequence[Sequence[RetrievedPage]], k: int = 60, top_k: int = 5
) -> list[RetrievedPage]:
    """Reciprocal rank fusion: score(page) = sum over rankings of 1 / (k + rank), rank from 1.

    Only ranks matter, so BM25 scores (unbounded) and MaxSim scores (sum over query tokens)
    combine without any calibration.
    """
    fused: dict[tuple[str, int], float] = {}
    for ranking in rankings:
        unique = list(dict.fromkeys(page.key for page in ranking))  # drop repeats, keep order
        for rank, key in enumerate(unique, start=1):
            fused[key] = fused.get(key, 0.0) + 1.0 / (k + rank)
    ordered = sorted(fused.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]
    return [RetrievedPage(manual_id=m, page_number=p, score=s) for (m, p), s in ordered]


class HybridRetriever:
    """Dense/visual retriever + BM25, fused with RRF. Each side contributes its top `depth`."""

    def __init__(
        self, dense: PageRetriever, keyword: PageRetriever, k: int = 60, depth: int = 20
    ) -> None:
        self.dense = dense
        self.keyword = keyword
        self.k = k
        self.depth = depth
        self.last_dense: list[RetrievedPage] = []  # kept for the refusal check (top dense score)

    def search(
        self, query: str, top_k: int = 5, manual_id: str | None = None
    ) -> list[RetrievedPage]:
        self.last_dense = self.dense.search(query, top_k=self.depth, manual_id=manual_id)
        keyword = self.keyword.search(query, top_k=self.depth, manual_id=manual_id)
        return rrf([self.last_dense, keyword], k=self.k, top_k=top_k)
