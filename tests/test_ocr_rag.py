import shutil
from pathlib import Path

import numpy as np
import pymupdf
import pytest

from manuallens.baseline.ocr_rag import (
    Chunk,
    OcrBaselineIndex,
    build_chunks,
    chunk_words,
    make_tesseract_ocr,
    page_text,
)
from manuallens.ingest.render import PageRecord

VOCAB = ["drain", "pump", "error", "e24", "torque", "bolt", "wiring", "fan", "motor", "filter"]


class BagOfWordsEmbedder:
    """Deterministic stand-in for a neural embedder: normalised word counts over VOCAB."""

    def _vec(self, text: str) -> np.ndarray:
        words = text.lower().split()
        v = np.array([words.count(w) for w in VOCAB], dtype=np.float32) + 1e-6
        return v / np.linalg.norm(v)

    def embed_documents(self, texts):
        return np.stack([self._vec(t) for t in texts])

    def embed_query(self, text):
        return self._vec(text)


def _rec(manual_id: str, page: int, text: str) -> PageRecord:
    return PageRecord(
        manual_id=manual_id,
        model="M",
        page_number=page,
        image_path=f"pages/{manual_id}/{page:04d}.png",
        text=text,
        width=10,
        height=10,
        has_text_layer=len(text) >= 20,
    )


def test_chunk_words_overlap_and_coverage():
    words = [f"w{i}" for i in range(25)]
    chunks = chunk_words(" ".join(words), max_words=10, overlap=3)
    assert [c.split()[0] for c in chunks] == ["w0", "w7", "w14", "w21"]
    assert all(len(c.split()) <= 10 for c in chunks)
    assert chunks[0].split()[-3:] == chunks[1].split()[:3]  # 3-word overlap
    assert chunks[-1].split()[-1] == "w24"  # nothing dropped at the end


def test_chunk_words_edge_cases():
    assert chunk_words("") == []
    assert chunk_words("one two", max_words=10, overlap=2) == ["one two"]
    with pytest.raises(ValueError):
        chunk_words("a b", max_words=5, overlap=5)


def test_page_text_uses_ocr_only_without_text_layer(tmp_path):
    calls = []

    def fake_ocr(path: Path) -> str:
        calls.append(path)
        return "  Fan motor wiring  "

    text_rec = _rec("m", 1, "Error E24 means the drain pump is blocked")
    scan_rec = _rec("m", 2, "")
    assert page_text(text_rec, tmp_path, fake_ocr, tmp_path / "ocr") == (
        text_rec.text,
        "text_layer",
    )
    assert page_text(scan_rec, tmp_path, fake_ocr, tmp_path / "ocr") == ("Fan motor wiring", "ocr")
    # second call hits the cache
    assert page_text(scan_rec, tmp_path, fake_ocr, tmp_path / "ocr") == ("Fan motor wiring", "ocr")
    assert len(calls) == 1


def _index(tmp_path) -> OcrBaselineIndex:
    records = [
        _rec("washer", 1, "error e24 drain pump blocked clean the filter"),
        _rec("washer", 2, "fan motor wiring diagram"),
        _rec("ac", 1, "torque for the bolt is 12 N.m"),
        _rec("ac", 2, "drain pump wiring for the ac unit"),
    ]
    chunks = build_chunks(records, tmp_path, lambda p: "", tmp_path / "ocr")
    return OcrBaselineIndex.build(chunks, BagOfWordsEmbedder())


def test_search_ranks_pages_and_filters(tmp_path):
    index = _index(tmp_path)
    top = index.search("e24 drain pump error", top_k=2)
    assert top[0].key == ("washer", 1)
    assert len(top) == 2 and top[0].score >= top[1].score
    only_ac = index.search("drain pump", top_k=5, manual_id="ac")
    assert {r.manual_id for r in only_ac} == {"ac"}
    assert only_ac[0].key == ("ac", 2)


def test_page_score_is_best_chunk():
    chunks = [
        Chunk(manual_id="m", page_number=1, text="torque", source="text_layer"),
        Chunk(manual_id="m", page_number=1, text="drain pump", source="text_layer"),
        Chunk(manual_id="m", page_number=2, text="drain", source="text_layer"),
    ]
    index = OcrBaselineIndex.build(chunks, BagOfWordsEmbedder())
    top = index.search("drain pump", top_k=5)
    assert [r.key for r in top] == [("m", 1), ("m", 2)]  # one entry per page, no duplicates
    assert top[0].score == pytest.approx(1.0, abs=1e-4)


def test_save_load_round_trip(tmp_path):
    index = _index(tmp_path)
    index.save(tmp_path / "idx", {"note": "test"})
    loaded = OcrBaselineIndex.load(tmp_path / "idx", BagOfWordsEmbedder())
    assert loaded.chunks == index.chunks
    assert np.array_equal(loaded.embeddings, index.embeddings)
    assert loaded.search("fan motor", 1) == index.search("fan motor", 1)


TESSERACT = shutil.which("tesseract") or (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe").is_file()
    else None
)


@pytest.mark.skipif(TESSERACT is None, reason="tesseract not installed")
def test_tesseract_reads_a_rendered_page(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 144), "DRAIN PUMP ERROR E24", fontsize=28)
    page.get_pixmap(dpi=150).save(tmp_path / "p.png")
    text = make_tesseract_ocr(TESSERACT)(tmp_path / "p.png")
    assert "E24" in text and "DRAIN" in text


def _ws_offsets(text):
    """Whitespace 'tokenizer' with character offsets, standing in for a HF fast tokenizer."""
    import re

    return [m.span() for m in re.finditer(r"\S+", text)]


def test_chunk_tokens_windows_follow_token_offsets():
    from manuallens.baseline.ocr_rag import chunk_tokens

    text = "  ".join(f"t{i}" for i in range(12))  # irregular spacing is preserved inside chunks
    chunks = chunk_tokens(text, _ws_offsets, max_tokens=5, overlap=2)
    assert chunks[0] == "t0  t1  t2  t3  t4"
    assert [c.split()[0] for c in chunks] == ["t0", "t3", "t6", "t9"]
    assert all(len(c.split()) <= 5 for c in chunks)
    assert chunks[-1].split()[-1] == "t11"
    assert chunk_tokens("", _ws_offsets) == []
    with pytest.raises(ValueError):
        chunk_tokens("a", _ws_offsets, max_tokens=3, overlap=3)


def test_hf_offsets_with_real_tokenizer_shape():
    from manuallens.baseline.ocr_rag import hf_offsets

    class Tok:
        def __call__(self, text, add_special_tokens, return_offsets_mapping):
            assert add_special_tokens is False and return_offsets_mapping is True
            return {"offset_mapping": [(0, 2), (2, 5)]}

    assert hf_offsets(Tok())("abcde") == [(0, 2), (2, 5)]
