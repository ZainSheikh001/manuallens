"""BM25 over page text, for exact tokens that embeddings blur: error codes (E7, U4, dE1),
connector names (CN40, S80) and part numbers (K10BO-1302WUE-C1).

Page text is the PDF text layer, or the OCR text the baseline cached for image-only pages.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from manuallens.ingest.render import PageRecord
from manuallens.retrieve.types import RetrievedPage

# A token is a run of letters/digits, optionally joined by -, . or / (keeps "K10BO-1302WUE-C1",
# "3.15", "1/4" whole). Each compound token also emits its parts, so "FTXS09LVJU" and the
# query "FTXS09" can still meet through the shared parts of hyphenated forms.
_TOKEN = re.compile(r"[a-z0-9]+(?:[-./][a-z0-9]+)*")
_STOP = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "can",
        "do",
        "does",
        "for",
        "from",
        "how",
        "i",
        "if",
        "in",
        "is",
        "it",
        "its",
        "my",
        "of",
        "on",
        "or",
        "should",
        "the",
        "this",
        "to",
        "what",
        "when",
        "where",
        "which",
        "why",
        "with",
        "you",
        "your",
    }
)


def tokenize(text: str) -> list[str]:
    out: list[str] = []
    for tok in _TOKEN.findall(text.lower()):
        if tok in _STOP:
            continue
        out.append(tok)
        if any(c in tok for c in "-./"):
            out.extend(p for p in re.split(r"[-./]", tok) if p and p not in _STOP)
    return out


def page_texts(
    records: Iterable[PageRecord], ocr_dir: Path | None = None
) -> list[tuple[str, int, str]]:
    """(manual_id, page_number, text), using cached OCR text for pages without a text layer."""
    rows = []
    for r in records:
        text = r.text
        if not r.has_text_layer and ocr_dir is not None:
            cached = ocr_dir / r.manual_id / f"{r.page_number:04d}.txt"
            if cached.is_file():
                text = cached.read_text(encoding="utf-8")
        rows.append((r.manual_id, r.page_number, text))
    return rows


class BM25Index:
    def __init__(self, pages: list[tuple[str, int, str]], k1: float = 1.2, b: float = 0.75) -> None:
        if not pages:
            raise ValueError("BM25Index needs at least one page")
        self.keys = [(m, p) for m, p, _ in pages]
        self._manual = np.array([m for m, _ in self.keys])
        corpus = [tokenize(t) or ["<empty>"] for _, _, t in pages]
        self.bm25 = BM25Okapi(corpus, k1=k1, b=b)

    def search(
        self, query: str, top_k: int = 5, manual_id: str | None = None
    ) -> list[RetrievedPage]:
        tokens = tokenize(query)
        if not tokens:
            return []
        scores = np.asarray(self.bm25.get_scores(tokens), dtype=np.float64)
        if manual_id is not None:
            scores = np.where(self._manual == manual_id, scores, -np.inf)
        order = np.argsort(-scores)[:top_k]
        return [
            RetrievedPage(
                manual_id=self.keys[i][0], page_number=self.keys[i][1], score=float(scores[i])
            )
            for i in order
            if np.isfinite(scores[i]) and scores[i] > 0
        ]
