import json

import pytest
from pydantic import ValidationError

from eval.gold import GoldQuestion, read_gold, select_split
from eval.run_eval import evaluate, to_markdown
from manuallens.retrieve.types import RetrievedPage


def _q(i: int, type_: str = "text", pages=(3,), split="dev", smoke=False, **kw) -> GoldQuestion:
    return GoldQuestion(
        id=f"q{i}",
        question=f"question {i}",
        type=type_,
        manual_id=None if type_ == "unanswerable" else "m",
        gold_pages=[] if type_ == "unanswerable" else list(pages),
        reference_answer="ref",
        split=split,
        smoke=smoke,
        **kw,
    )


class FixedRetriever:
    def __init__(self, ranking: dict[str, list[int]]):
        self.ranking = ranking

    def search(self, query, top_k=5, manual_id=None):
        pages = self.ranking[query]
        return [
            RetrievedPage(manual_id="m", page_number=p, score=1 - i / 10)
            for i, p in enumerate(pages)
        ][:top_k]


def test_gold_validation_rules():
    base = _q(1).model_dump()
    with pytest.raises(ValidationError):  # unanswerable but has gold pages
        GoldQuestion(**{**base, "type": "unanswerable"})
    with pytest.raises(ValidationError):  # answerable but no gold pages
        GoldQuestion(**{**base, "gold_pages": []})
    with pytest.raises(ValidationError):
        GoldQuestion(**{**base, "gold_pages": [0]})
    with pytest.raises(ValidationError):
        GoldQuestion(**{**_q(1).model_dump(), "type": "photo"})  # no photo_path
    with pytest.raises(ValidationError):
        GoldQuestion(**{**_q(1).model_dump(), "split": "test", "smoke": True})


def test_read_gold_and_splits(tmp_path):
    qs = [_q(1, smoke=True), _q(2, split="test"), _q(3, "unanswerable")]
    path = tmp_path / "g.jsonl"
    path.write_text("\n".join(q.model_dump_json() for q in qs) + "\n", encoding="utf-8")
    loaded = read_gold(path)
    assert loaded == qs
    assert [q.id for q in select_split(loaded, "smoke")] == ["q1"]
    assert [q.id for q in select_split(loaded, "test")] == ["q2"]
    assert len(select_split(loaded, "all")) == 3
    path.write_text(
        qs[0].model_dump_json() + "\n" + qs[0].model_dump_json() + "\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="duplicate"):
        read_gold(path)


def test_evaluate_scores_and_skips_unanswerable():
    qs = [_q(1, pages=(3,)), _q(2, "table", pages=(9,)), _q(3, "unanswerable")]
    retriever = FixedRetriever({"question 1": [3, 4, 5], "question 2": [1, 2, 3, 4, 5, 6, 9]})
    res = evaluate(retriever, qs, top_k=10)
    assert res["n_scored"] == 2
    assert res["overall"]["recall@1"][0] == pytest.approx(0.5)
    assert res["overall"]["recall@5"][0] == pytest.approx(0.5)
    assert res["overall"]["recall@10"][0] == pytest.approx(1.0)
    assert set(res["by_type"]) == {"text", "table"}
    md = to_markdown(
        {
            "created": "now",
            "git_commit": "abc",
            "config": {"system": "fixed", "split": "dev"},
            "results": res,
        }
    )
    assert "Provisional" in md and "| q2 | table |" in md
    json.dumps(res)  # report must be JSON-serialisable
