import math

import numpy as np
import pytest

from eval.metrics import (
    bootstrap_ci,
    ndcg_at_k,
    normalize_value,
    numeric_exact_match,
    recall_at_k,
    reciprocal_rank,
)

A, B, C, D = ("m", 1), ("m", 2), ("m", 3), ("m", 4)


def test_recall_hit_and_miss():
    assert recall_at_k([A, B, C], {C}, k=3) == 1.0
    assert recall_at_k([A, B, C], {C}, k=2) == 0.0
    assert recall_at_k([A, A, A, C], {C}, k=2) == 1.0  # duplicates do not use up slots


def test_recall_requires_gold():
    with pytest.raises(ValueError):
        recall_at_k([A], set(), k=1)


def test_ndcg_perfect_and_positions():
    assert ndcg_at_k([A, B], {A, B}, k=10) == pytest.approx(1.0)
    assert ndcg_at_k([B, A], {A}, k=10) == pytest.approx(1 / math.log2(3))
    assert ndcg_at_k([C, D], {A}, k=10) == 0.0
    # two gold pages, one found at rank 1: DCG = 1, IDCG = 1 + 1/log2(3)
    assert ndcg_at_k([A, C], {A, B}, k=10) == pytest.approx(1 / (1 + 1 / math.log2(3)))


def test_reciprocal_rank():
    assert reciprocal_rank([C, B, A], {A}) == pytest.approx(1 / 3)
    assert reciprocal_rank([C], {A}) == 0.0


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("12 N·m", "12N.m"),
        ("12 N.m", "12 nm"),
        ("1,200 rpm", "1200rpm"),
        ("0.50 mm", "0.5 mm"),
        ("102°C", "102 °c"),
        ("4.7 kΩ", "4.7 kohm"),
    ],
)
def test_normalize_value_equivalences(a, b):
    assert normalize_value(a) == normalize_value(b)


def test_normalize_keeps_different_numbers_apart():
    assert normalize_value("12 N·m") != normalize_value("21 N·m")
    assert normalize_value("0.5 mm") != normalize_value("5 mm")


def test_numeric_exact_match():
    answer = "Tighten to 12 N·m (106 lbf·in), then check 0.50 mm clearance."
    assert numeric_exact_match(answer, ["12 N.m", "0.5 mm"]) == 1.0
    assert numeric_exact_match(answer, ["12 N.m", "15 mm"]) == 0.5


def test_bootstrap_ci_is_reproducible_and_brackets_mean():
    scores = [1, 0, 1, 1, 0, 1, 1, 1, 0, 1]
    est, lo, hi = bootstrap_ci(scores, seed=42)
    assert est == pytest.approx(0.7)
    assert lo <= est <= hi
    assert (est, lo, hi) == bootstrap_ci(scores, seed=42)


def test_bootstrap_constant_scores_have_zero_width():
    est, lo, hi = bootstrap_ci(np.ones(20))
    assert est == lo == hi == 1.0
