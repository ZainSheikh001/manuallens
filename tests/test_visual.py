import numpy as np
import pytest
from qdrant_client import QdrantClient

from manuallens.ingest.embed import embed_pages, embed_queries, page_embedding_path
from manuallens.ingest.index import ensure_collection, index_size, point_id, upsert_pages
from manuallens.ingest.render import PageRecord
from manuallens.retrieve.encoder import CachedQueryEncoder, query_key
from manuallens.retrieve.maxsim import maxsim, maxsim_scores
from manuallens.retrieve.visual import VisualRetriever

DIM = 16


def _norm(x):
    return (x / np.linalg.norm(x, axis=-1, keepdims=True)).astype(np.float32)


class FakeEncoder:
    """Deterministic multivectors: each word maps to a fixed random unit vector; a page is
    the bag of its (fake) words, read from the image file name."""

    def __init__(self):
        self.calls = 0

    def _word(self, w: str) -> np.ndarray:
        seed = int.from_bytes(w.encode(), "little") % (2**32)
        return _norm(np.random.default_rng(seed).normal(size=DIM))

    def encode_queries(self, texts):
        return [np.stack([self._word(w) for w in t.lower().split()]) for t in texts]

    def encode_images(self, paths):
        self.calls += 1
        return [np.stack([self._word(w) for w in p.read_text().split()]) for p in paths]


def _rec(manual_id, page, words, tmp_path) -> PageRecord:
    rel = f"pages/{manual_id}/{page:04d}.png"
    (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / rel).write_text(words)  # stand-in "image": the fake encoder reads the words
    return PageRecord(
        manual_id=manual_id,
        model="M",
        page_number=page,
        image_path=rel,
        text=words,
        width=1,
        height=1,
        has_text_layer=True,
    )


@pytest.fixture
def corpus(tmp_path):
    recs = [
        _rec("washer", 1, "drain pump filter error oe", tmp_path),
        _rec("washer", 2, "door lock wiring motor", tmp_path),
        _rec("ac", 1, "thermistor resistance table kohm", tmp_path),
        _rec("ac", 2, "drain pan pump float switch", tmp_path),
    ]
    emb_dir = tmp_path / "emb"
    enc = FakeEncoder()
    stats = embed_pages(recs, tmp_path, emb_dir, enc, batch_size=3)
    return recs, emb_dir, enc, stats


def test_maxsim_matches_definition():
    rng = np.random.default_rng(1)
    q = _norm(rng.normal(size=(3, DIM)))
    docs = [_norm(rng.normal(size=(n, DIM))) for n in (5, 1, 9)]
    loops = [sum(max(float(qi @ dj) for dj in d) for qi in q) for d in docs]
    assert np.allclose(maxsim_scores(q, docs), loops, atol=1e-5)
    assert maxsim(q, docs[0]) == pytest.approx(loops[0], abs=1e-5)
    with pytest.raises(ValueError):
        maxsim_scores(q, [np.zeros((0, DIM))])


def test_embed_pages_is_resumable(corpus, tmp_path):
    recs, emb_dir, enc, stats = corpus
    assert stats == {"embedded": 4, "vectors": 18}
    assert page_embedding_path(emb_dir, "ac", 2).is_file()
    assert np.load(page_embedding_path(emb_dir, "ac", 2)).dtype == np.float16
    again = embed_pages(recs, tmp_path, emb_dir, enc)
    assert again["embedded"] == 0


def test_query_cache_and_fallback(tmp_path):
    enc = FakeEncoder()
    assert embed_queries(["drain pump", "drain pump"], tmp_path, enc) == 1
    cached = CachedQueryEncoder(tmp_path / "queries")
    assert cached.encode_queries(["drain pump"])[0].shape == (2, DIM)
    with pytest.raises(KeyError):
        cached.encode_queries(["not cached"])
    live = CachedQueryEncoder(tmp_path / "queries", fallback=enc)
    live.encode_queries(["new query"])
    assert (tmp_path / "queries" / f"{query_key('new query')}.npy").is_file()
    assert (live.hits, live.misses) == (0, 1)


def test_qdrant_maxsim_matches_numpy_and_filters(corpus):
    recs, emb_dir, enc, _ = corpus
    client = QdrantClient(":memory:")
    ensure_collection(client, "pages", dim=DIM)
    stats = upsert_pages(client, "pages", recs, emb_dir, batch_size=3)
    assert stats == {"pages": 4, "vectors": 18}
    upsert_pages(client, "pages", recs, emb_dir)  # idempotent: same ids
    assert client.count("pages").count == 4

    retriever = VisualRetriever(client, "pages", enc)
    query = "drain pump error"
    hits = retriever.search(query, top_k=4)
    q = enc.encode_queries([query])[0]
    docs = [np.load(page_embedding_path(emb_dir, r.manual_id, r.page_number)) for r in recs]
    expected = np.argsort(-maxsim_scores(q, docs))
    assert [h.key for h in hits] == [(recs[i].manual_id, recs[i].page_number) for i in expected]
    assert hits[0].key == ("washer", 1)

    only_ac = retriever.search("drain pump", top_k=4, manual_id="ac")
    assert {h.manual_id for h in only_ac} == {"ac"} and only_ac[0].key == ("ac", 2)


def test_point_ids_and_size():
    assert point_id("ac", 1) == point_id("ac", 1) != point_id("ac", 2)
    size = index_size(pages=3000, vectors=3000 * 750)
    assert size["vectors_per_page"] == 750.0
    assert size["float32_gb"] == pytest.approx(1.152)
    assert size["binary_gb"] == pytest.approx(0.036)
