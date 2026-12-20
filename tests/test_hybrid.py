import pytest

from manuallens.ingest.render import PageRecord
from manuallens.retrieve.bm25 import BM25Index, page_texts, tokenize
from manuallens.retrieve.fusion import HybridRetriever, route, rrf
from manuallens.retrieve.types import RetrievedPage


def P(m, p, s=0.0):
    return RetrievedPage(manual_id=m, page_number=p, score=s)


def test_tokenize_keeps_codes_and_parts():
    toks = tokenize("Main PCB K10BO-1302WUE-C1, fuse 3.15 A; error dE1 on the CN40")
    assert "k10bo-1302wue-c1" in toks and "1302wue" in toks
    assert "3.15" in toks and "de1" in toks and "cn40" in toks
    assert "the" not in toks and "on" not in toks


def test_bm25_finds_exact_code_and_filters():
    idx = BM25Index(
        [
            ("ac", 1, "E7 DC fan lock. E6 compressor lock."),
            ("ac", 2, "Fan motor wiring and connector S70"),
            ("washer", 1, "OE water outlet error, drain hose kinked"),
            ("washer", 2, "Clean the drain pump filter"),
        ]
    )
    assert idx.search("what does E7 mean", 1)[0].key == ("ac", 1)
    assert idx.search("OE error", 1)[0].key == ("washer", 1)
    assert idx.search("drain", 5, manual_id="ac") == []
    assert idx.search("the of", 5) == []


def test_page_texts_uses_ocr_cache(tmp_path):
    (tmp_path / "m").mkdir()
    (tmp_path / "m" / "0002.txt").write_text("scanned spin speed table", encoding="utf-8")
    recs = [
        PageRecord(
            manual_id="m",
            model="M",
            page_number=n,
            image_path="x",
            text=t,
            width=1,
            height=1,
            has_text_layer=bool(t),
        )
        for n, t in [(1, "a text layer page with enough characters"), (2, "")]
    ]
    rows = page_texts(recs, tmp_path)
    assert rows[1] == ("m", 2, "scanned spin speed table")


@pytest.mark.parametrize(
    ("query", "kind"),
    [
        ("E7", "error_code"),
        ("dE1", "error_code"),
        ("5E", "error_code"),
        ("My washer shows OE, what now?", "error_code"),
        ("What does error code U4 mean?", "error_code"),
        ("Daikin FTXM: what is error F8?", "error_code"),
        ("How do I clean the drain pump filter?", "text"),
        ("What is the torque for the FTXS09LVJU flare nut?", "text"),
    ],
)
def test_route(query, kind):
    assert route(query) == kind


def test_rrf_math_and_dedupe():
    a = [P("m", 1), P("m", 2), P("m", 3)]
    b = [P("m", 3), P("m", 3), P("m", 1)]
    fused = rrf([a, b], k=60, top_k=3)
    assert fused[0].key == ("m", 1)  # ranks 1 and 2: 1/61 + 1/62
    assert fused[0].score == pytest.approx(1 / 61 + 1 / 62)
    assert fused[1].key == ("m", 3)  # ranks 3 and 1: 1/63 + 1/61 (the repeat is dropped)
    assert [p.key for p in fused] == [("m", 1), ("m", 3), ("m", 2)]


class Fixed:
    def __init__(self, pages):
        self.pages = pages
        self.calls = []

    def search(self, query, top_k=5, manual_id=None):
        self.calls.append((query, top_k, manual_id))
        return self.pages[:top_k]


def test_hybrid_passes_filter_and_depth():
    dense = Fixed([P("a", 1, 9.0), P("a", 2, 8.0)])
    kw = Fixed([P("a", 2, 3.0)])
    h = HybridRetriever(dense, kw, depth=7)
    out = h.search("q", top_k=2, manual_id="a")
    assert out[0].key == ("a", 2)
    assert dense.calls == [("q", 7, "a")] and kw.calls == [("q", 7, "a")]
    assert h.last_dense[0].score == 9.0
