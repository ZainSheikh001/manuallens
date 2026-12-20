"""Exercise: Recall@k and nDCG@k in plain NumPy, vectorised over many queries.

Run: uv run python notebooks/exercises/retrieval_metrics.py

The idea: turn each ranked list into a 0/1 "relevance matrix" rel[q, i] = 1 if the
item at rank i for query q is relevant. Every retrieval metric is then a reduction
over that matrix. eval/metrics.py has the readable per-query versions used in reports;
this file checks they agree.
"""

from __future__ import annotations

import numpy as np


def relevance_matrix(ranked: list[list[int]], relevant: list[set[int]], k: int) -> np.ndarray:
    rel = np.zeros((len(ranked), k))
    for q, (r, g) in enumerate(zip(ranked, relevant, strict=True)):
        for i, item in enumerate(r[:k]):
            rel[q, i] = item in g
    return rel


def recall_at_k(rel: np.ndarray) -> np.ndarray:
    """Per query: 1 if any relevant item appears in the first k columns."""
    return (rel.sum(axis=1) > 0).astype(float)


def ndcg_at_k(rel: np.ndarray, n_relevant: np.ndarray) -> np.ndarray:
    """Per query: DCG / ideal DCG, with discount 1 / log2(rank + 1)."""
    k = rel.shape[1]
    discounts = 1.0 / np.log2(np.arange(2, k + 2))  # ranks 1..k -> log2(2..k+1)
    dcg = rel @ discounts
    ideal = np.array([discounts[: min(int(n), k)].sum() for n in n_relevant])
    return dcg / ideal


if __name__ == "__main__":
    from eval.metrics import ndcg_at_k as ndcg_ref
    from eval.metrics import recall_at_k as recall_ref

    rng = np.random.default_rng(0)
    ranked = [list(rng.permutation(50)[:10]) for _ in range(200)]
    relevant = [set(rng.choice(50, size=rng.integers(1, 4), replace=False)) for _ in range(200)]
    k = 5
    rel = relevance_matrix(ranked, relevant, k)
    r = recall_at_k(rel)
    n = ndcg_at_k(rel, np.array([len(g) for g in relevant]))
    r_ref = np.array([recall_ref(a, b, k) for a, b in zip(ranked, relevant, strict=True)])
    n_ref = np.array([ndcg_ref(a, b, k) for a, b in zip(ranked, relevant, strict=True)])
    assert np.allclose(r, r_ref) and np.allclose(n, n_ref)
    print(f"Recall@{k} = {r.mean():.3f}   nDCG@{k} = {n.mean():.3f}   (matches eval/metrics.py)")
