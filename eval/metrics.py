"""Evaluation metrics. Retrieval metrics work on page keys such as ("daikin_rx_w", 37).

Conventions
- `ranked` is the system's ranking, best first. Duplicates are ignored after their first position.
- `relevant` is the set of gold pages. Any one of them counts as a hit (gold pages are
  alternatives that each answer the question, e.g. the same table repeated in two places).
- Questions with no relevant pages (unanswerable) are excluded from retrieval metrics.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Hashable, Sequence
from typing import TypeVar

import numpy as np

K = TypeVar("K", bound=Hashable)


def _dedupe(ranked: Sequence[K]) -> list[K]:
    seen: set[K] = set()
    out: list[K] = []
    for item in ranked:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def recall_at_k(ranked: Sequence[K], relevant: set[K], k: int) -> float:
    """1.0 if any gold page is in the top k, else 0.0 ("success@k", the PRD's page Recall@k)."""
    if not relevant:
        raise ValueError("recall_at_k needs at least one relevant page")
    return 1.0 if any(p in relevant for p in _dedupe(ranked)[:k]) else 0.0


def ndcg_at_k(ranked: Sequence[K], relevant: set[K], k: int) -> float:
    """Binary-relevance nDCG@k. The ideal ranking puts every gold page first."""
    if not relevant:
        raise ValueError("ndcg_at_k needs at least one relevant page")
    top = _dedupe(ranked)[:k]
    dcg = sum(1.0 / math.log2(i + 2) for i, p in enumerate(top) if p in relevant)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(min(len(relevant), k)))
    return dcg / idcg


def reciprocal_rank(ranked: Sequence[K], relevant: set[K]) -> float:
    for i, p in enumerate(_dedupe(ranked)):
        if p in relevant:
            return 1.0 / (i + 1)
    return 0.0


_UNIT_ALIASES = {
    "n·m": "nm",
    "n.m": "nm",
    "nm": "nm",
    "n-m": "nm",
    "°c": "c",
    "ºc": "c",
    "degc": "c",
    "°f": "f",
    "ºf": "f",
    "degf": "f",
    "kgf·cm": "kgfcm",
    "kgf.cm": "kgfcm",
    "lbf·in": "lbfin",
    "lbf.in": "lbfin",
    "lbf·ft": "lbfft",
    "lbf.ft": "lbfft",
    "ohms": "ohm",
    "ω": "ohm",  # "Ω" after lower-casing
}


def normalize_value(value: str) -> str:
    """Normalise a numeric value with units for exact match: case, spacing, unit spellings.

    Examples: "12 N·m", "12N.m" and "12 nm" all become "12nm"; "1,200 rpm" becomes "1200rpm";
    "0.50 mm" and "0.5 mm" both become "0.5mm". Different numbers never collide.
    """
    v = value.strip().lower().replace("\u2009", " ").replace("\u00a0", " ")
    for alias, canon in sorted(_UNIT_ALIASES.items(), key=lambda kv: -len(kv[0])):
        v = v.replace(alias, canon)
    v = re.sub(r"(?<=\d),(?=\d{3}\b)", "", v)  # thousands separators

    def _num(m: re.Match[str]) -> str:
        s = m.group(0)
        if "." in s:
            s = s.rstrip("0").rstrip(".")
        return s

    v = re.sub(r"\d+\.\d+", _num, v)
    return re.sub(r"\s+", "", v)


def numeric_exact_match(answer: str, values: Sequence[str]) -> float:
    """Fraction of gold values that appear (normalised) in the answer text."""
    if not values:
        raise ValueError("numeric_exact_match needs at least one gold value")
    haystack = normalize_value(answer)
    return sum(normalize_value(v) in haystack for v in values) / len(values)


def bootstrap_ci(
    scores: Sequence[float],
    stat: Callable[[np.ndarray], float] = np.mean,
    n_resamples: int = 1000,
    alpha: float = 0.05,
    seed: int = 0,
) -> tuple[float, float, float]:
    """Point estimate and percentile bootstrap (1 - alpha) CI over per-question scores."""
    arr = np.asarray(scores, dtype=float)
    if arr.size == 0:
        raise ValueError("bootstrap_ci needs at least one score")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(n_resamples, arr.size))
    boots = np.array([stat(arr[row]) for row in idx])
    lo, hi = np.quantile(boots, [alpha / 2, 1 - alpha / 2])
    return float(stat(arr)), float(lo), float(hi)
