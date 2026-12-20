import json

import pytest
from fastapi.testclient import TestClient

from manuallens.api.app import MAX_UPLOAD_BYTES, Deps, create_app
from manuallens.generate.answer import AnswerService
from manuallens.generate.llm import LLMResult, Usage
from manuallens.retrieve.types import RetrievedPage

GOOD = {
    "answer": "E7 is a DC fan lock [ac p2].",
    "supported": True,
    "citations": [{"manual_id": "ac", "page_number": 2}],
}


class FakeLLM:
    model = "fake"

    def __init__(self):
        self.prompts = []

    def generate(self, prompt, images=(), json_schema=None):
        self.prompts.append(prompt)
        if json_schema is None:  # photo description
            return LLMResult("outdoor fan motor connector", Usage(10, 5), self.model)
        return LLMResult(json.dumps(GOOD), Usage(100, 20, 0.002), self.model)


class Fixed:
    def __init__(self):
        self.queries = []

    def search(self, query, top_k=5, manual_id=None):
        self.queries.append((query, manual_id))
        return [RetrievedPage(manual_id="ac", page_number=2, score=10.0)]


def page_png(manual_id, page):
    if (manual_id, page) != ("ac", 2):
        raise FileNotFoundError
    return b"\x89PNG fake"


@pytest.fixture
def ctx():
    llm, ret = FakeLLM(), Fixed()
    svc = AnswerService(ret, llm, page_png, {"ac": "Daikin X"})
    manuals = [
        {"manual_id": "ac", "title": "AC", "brand": "Daikin", "model": "X", "category": "ac"}
    ]
    app = create_app(
        Deps(svc, llm, page_png, manuals, ["http://localhost:3000"], rate_per_minute=5)
    )
    return TestClient(app), llm, ret


def test_health_and_manuals(ctx):
    client, *_ = ctx
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/manuals").json()[0]["manual_id"] == "ac"


def test_query_returns_cited_answer_and_notice(ctx):
    client, _, ret = ctx
    r = client.post("/query", json={"question": "What is E7?", "manual_id": "ac"})
    body = r.json()
    assert r.status_code == 200 and body["status"] == "answered"
    assert body["citations"][0]["image_url"] == "/pages/ac/2"
    assert "Check every value" in body["safety_notice"]
    assert ret.queries[-1] == ("What is E7?", "ac")


def test_query_validation(ctx):
    client, *_ = ctx
    assert client.post("/query", json={"question": "x"}).status_code == 422
    assert (
        client.post("/query", json={"question": "valid q", "manual_id": "../etc"}).status_code
        == 422
    )
    assert (
        client.post("/query", json={"question": "valid q", "manual_id": "nope"}).status_code == 422
    )


def test_page_endpoint(ctx):
    client, *_ = ctx
    r = client.get("/pages/ac/2")
    assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    assert client.get("/pages/ac/3").status_code == 404
    assert client.get("/pages/unknown/1").status_code == 404


def test_photo_query_describes_then_searches(ctx):
    client, _, ret = ctx
    r = client.post(
        "/query/photo",
        files={"photo": ("p.jpg", b"jpegbytes", "image/jpeg")},
        data={"question": "what is this?"},
    )
    assert r.status_code == 200
    assert r.json()["photo_description"] == "outdoor fan motor connector"
    assert ret.queries[-1][0] == "what is this? outdoor fan motor connector"


def test_photo_limits(ctx):
    client, *_ = ctx
    big = b"0" * (MAX_UPLOAD_BYTES + 1)
    r = client.post("/query/photo", files={"photo": ("p.jpg", big, "image/jpeg")})
    assert r.status_code == 413
    r = client.post("/query/photo", files={"photo": ("p.gif", b"GIF", "image/gif")})
    assert r.status_code == 415


def test_rate_limit_and_cors(ctx):
    client, *_ = ctx
    codes = [client.post("/query", json={"question": "What is E7?"}).status_code for _ in range(6)]
    assert codes[:5] == [200] * 5 and codes[5] == 429
    pre = client.options(
        "/query",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in pre.headers
    ok = client.options(
        "/query",
        headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"},
    )
    assert ok.headers["access-control-allow-origin"] == "http://localhost:3000"
