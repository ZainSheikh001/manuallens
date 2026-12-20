"""Exercise: late interaction (MaxSim) by hand, and why it beats a single pooled vector.

Run: uv run python notebooks/exercises/maxsim.py

1. Score with explicit loops (the definition).
2. Score with one matmul per page (what you would write in practice).
3. Compare with mean-pooling each page into ONE vector, as a dense retriever would.
   A page whose relevant content sits in a few patches (a part number in a corner of a
   wiring diagram) gets diluted by pooling but keeps its full signal under MaxSim.
"""

from __future__ import annotations

import numpy as np

from manuallens.retrieve.maxsim import maxsim, maxsim_scores


def normalise(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def maxsim_loops(q: np.ndarray, d: np.ndarray) -> float:
    total = 0.0
    for qi in q:  # each query token...
        best = -np.inf
        for dj in d:  # ...finds its most similar page patch
            best = max(best, float(qi @ dj))
        total += best
    return total


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    dim = 128
    query = normalise(rng.normal(size=(6, dim)))

    # 50 distractor pages of 700 random patches, plus one target page: 694 random patches
    # and 6 patches that closely match the query tokens (the "part number in the corner").
    pages = [normalise(rng.normal(size=(700, dim))) for _ in range(50)]
    target = normalise(rng.normal(size=(700, dim)))
    # noise of norm ~0.5 per patch: similar to the query token, not identical
    target[:6] = normalise(query + 0.5 / np.sqrt(dim) * rng.normal(size=query.shape))
    pages.append(target)

    assert np.isclose(maxsim_loops(query, target), maxsim(query, target), atol=1e-4)
    scores = maxsim_scores(query, pages)
    assert np.allclose(scores, [maxsim(query, p) for p in pages], atol=1e-4)

    pooled_q = normalise(query.mean(axis=0))
    pooled = np.array([normalise(p.mean(axis=0)) @ pooled_q for p in pages])

    rank_maxsim = int((scores > scores[-1]).sum()) + 1
    rank_pooled = int((pooled > pooled[-1]).sum()) + 1
    print(f"target page rank with MaxSim:       {rank_maxsim} of {len(pages)}")
    print(f"target page rank with mean pooling: {rank_pooled} of {len(pages)}")
    print(f"index size: {sum(p.shape[0] for p in pages)} vectors (MaxSim) vs {len(pages)} (pooled)")
