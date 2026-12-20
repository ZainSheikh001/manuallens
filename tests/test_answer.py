import json

import pytest

from manuallens.generate.answer import ANSWER_SCHEMA, AnswerService, build_prompt
from manuallens.generate.llm import DiskCache, LLMResult, Usage, cache_key
from manuallens.retrieve.types import RetrievedPage


def P(m, p, s):
    return RetrievedPage(manual_id=m, page_number=p, score=s)


class FakeLLM:
    model = "fake-1"

    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def generate(self, prompt, images=(), json_schema=None):
        self.calls.append((prompt, list(images), json_schema))
        text = self.payload if isinstance(self.payload, str) else json.dumps(self.payload)
        return LLMResult(text, Usage(100, 20, 0.001), self.model)


class Fixed:
    def __init__(self, pages):
        self.pages = pages

    def search(self, query, top_k=5, manual_id=None):
        return self.pages[:top_k]


PAGES = [P("daikin_ftxs_fdxs_l", 104, 12.0), P("daikin_ftxs_fdxs_l", 105, 11.0), P("x", 1, 5.0)]


def service(payload, pages=PAGES, threshold=0.0):
    llm = FakeLLM(payload)
    svc = AnswerService(Fixed(pages), llm, lambda m, p: f"{m}:{p}".encode(), {}, threshold)
    return svc, llm


def test_answered_with_valid_citation():
    svc, llm = service(
        {
            "answer": "E7 is a DC fan lock [daikin_ftxs_fdxs_l p104].",
            "supported": True,
            "citations": [{"manual_id": "daikin_ftxs_fdxs_l", "page_number": 104}],
        }
    )
    a = svc.answer("What is E7?")
    assert a.status == "answered"
    assert [(c.manual_id, c.page_number) for c in a.citations] == [("daikin_ftxs_fdxs_l", 104)]
    prompt, images, schema = llm.calls[0]
    assert len(images) == 3 and schema == ANSWER_SCHEMA
    assert "[daikin_ftxs_fdxs_l p104]" in prompt
    assert a.usage.input_tokens == 100


def test_refuses_below_threshold_without_calling_llm():
    svc, llm = service({}, threshold=50.0)
    a = svc.answer("anything")
    assert a.status == "refused" and "threshold" in a.refusal_reason
    assert llm.calls == []


def test_refuses_when_unsupported_or_invalid():
    svc, _ = service({"answer": "Not in these pages.", "supported": False, "citations": []})
    assert svc.answer("q").refusal_reason == "model found no support in the pages"
    svc, _ = service("not json")
    assert svc.answer("q").refusal_reason == "model returned invalid JSON"


def test_rejects_citations_to_pages_not_shown_and_uncited_numbers():
    svc, _ = service(
        {
            "answer": "Use 12 N·m [other_manual p9].",
            "supported": True,
            "citations": [{"manual_id": "other_manual", "page_number": 9}],
        }
    )
    assert svc.answer("q").refusal_reason == "answer cited no page it was shown"
    svc, _ = service(
        {
            "answer": "Tighten to 12 N·m.",
            "supported": True,
            "citations": [{"manual_id": "x", "page_number": 1}],
        }
    )
    assert "numbers" in svc.answer("q").refusal_reason


def test_no_pages_is_a_refusal():
    svc, _ = service({}, pages=[])
    assert svc.answer("q").status == "refused"


def test_prompt_lists_pages_with_model_names():
    prompt = build_prompt("q?", PAGES[:1], {"daikin_ftxs_fdxs_l": "FTXS LVJU"})
    assert "1. [daikin_ftxs_fdxs_l p104] (FTXS LVJU)" in prompt


def test_cache_key_and_disk_cache(tmp_path):
    k1 = cache_key("m", "p", [b"img"], {"a": 1})
    assert k1 == cache_key("m", "p", [b"img"], {"a": 1})
    assert k1 != cache_key("m", "p", [b"img2"], {"a": 1})
    assert k1 != cache_key("m2", "p", [b"img"], {"a": 1})
    cache = DiskCache(tmp_path)
    assert cache.get(k1) is None
    cache.put(k1, LLMResult("{}", Usage(1, 2, 0.5), "m"))
    hit = cache.get(k1)
    assert hit.cached and hit.usage.output_tokens == 2 and hit.text == "{}"


@pytest.mark.parametrize("bad", [{"answer": "x"}, {"supported": True}])
def test_schema_requires_fields(bad):
    from pydantic import ValidationError

    from manuallens.generate.answer import LLMAnswer

    with pytest.raises(ValidationError):
        LLMAnswer.model_validate(bad)
