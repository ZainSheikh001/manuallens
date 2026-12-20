"""Late-interaction (ColBERT / ColPali) scoring in NumPy.

A query is a matrix Q (n_query_tokens x d); a page is a matrix D (n_patches x d); all rows
are L2-normalised. MaxSim lets every query token find its best-matching patch and sums
those best matches:

    score(Q, D) = sum_i max_j  Q[i] . D[j]

Qdrant computes the same thing server-side with the MAX_SIM multivector comparator; this
module is the reference used in tests, the exercise and the small in-memory index.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np


def maxsim(query: np.ndarray, doc: np.ndarray) -> float:
    """MaxSim score of one query against one page."""
    sims = query.astype(np.float32) @ doc.astype(np.float32).T  # (q_tokens, d_patches)
    return float(sims.max(axis=1).sum())


def maxsim_scores(query: np.ndarray, docs: Sequence[np.ndarray]) -> np.ndarray:
    """MaxSim of one query against many pages of different lengths.

    Pages are concatenated into one matrix so the similarities come from a single matmul,
    then each page's slice is max-reduced (`np.maximum.reduceat`).
    """
    if not docs:
        return np.zeros(0, dtype=np.float32)
    lengths = np.array([d.shape[0] for d in docs])
    if (lengths == 0).any():
        raise ValueError("every page needs at least one vector")
    stacked = np.concatenate(docs).astype(np.float32)  # (total_patches, d)
    sims = query.astype(np.float32) @ stacked.T  # (q_tokens, total_patches)
    starts = np.concatenate([[0], np.cumsum(lengths)[:-1]])
    best_per_page = np.maximum.reduceat(sims, starts, axis=1)  # (q_tokens, n_pages)
    return best_per_page.sum(axis=0)
