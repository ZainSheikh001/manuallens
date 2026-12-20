"""OCR baseline: page text (text layer, or Tesseract when there is none) -> token chunks ->
dense embeddings -> page ranking by each page's best chunk.

Build: uv run python -m manuallens.baseline.ocr_rag build
Query: uv run python -m manuallens.baseline.ocr_rag query "E7 error on outdoor unit"
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable, Iterable, Sequence
from functools import partial
from pathlib import Path
from typing import Any, Literal, Protocol

import numpy as np
from pydantic import BaseModel

from manuallens.config import get_settings
from manuallens.ingest.render import PageRecord, read_pages_jsonl
from manuallens.retrieve.types import RetrievedPage

# PRD: ~500-token chunks with 50 overlap, counted with the embedder's own tokenizer.
# (A first build split by words, assuming ~1.4 tokens/word; service-manual text with part
# numbers runs far denser, and 19% of chunks overflowed the 512-token limit and were cut.)
CHUNK_TOKENS = 500
OVERLAP_TOKENS = 50
CHUNK_WORDS = 350
OVERLAP_WORDS = 35
BGE_QUERY_PROMPT = "Represent this sentence for searching relevant passages: "

TextSource = Literal["text_layer", "ocr"]


class Chunk(BaseModel):
    manual_id: str
    page_number: int
    text: str
    source: TextSource


class Embedder(Protocol):
    def embed_documents(self, texts: Sequence[str]) -> np.ndarray: ...
    def embed_query(self, text: str) -> np.ndarray: ...


class SentenceTransformerEmbedder:
    """Unit-normalised embeddings, so a dot product is cosine similarity."""

    def __init__(self, model_name: str, batch_size: int = 32) -> None:
        from sentence_transformers import SentenceTransformer  # heavy import, load lazily

        self.model_name = model_name
        self.batch_size = batch_size
        self.model = SentenceTransformer(model_name, device="cpu")
        self.model.max_seq_length = 512
        self.query_prompt = BGE_QUERY_PROMPT if "bge" in model_name.lower() else ""

    def embed_documents(self, texts: Sequence[str]) -> np.ndarray:
        return self.model.encode(
            list(texts),
            batch_size=self.batch_size,
            normalize_embeddings=True,
            show_progress_bar=True,
            convert_to_numpy=True,
        ).astype(np.float32)

    def embed_query(self, text: str) -> np.ndarray:
        return self.model.encode(
            [text], prompt=self.query_prompt, normalize_embeddings=True, convert_to_numpy=True
        )[0].astype(np.float32)


def chunk_words(text: str, max_words: int = CHUNK_WORDS, overlap: int = OVERLAP_WORDS) -> list[str]:
    """Split text into overlapping windows of whitespace words. Empty text gives no chunks."""
    if overlap >= max_words:
        raise ValueError("overlap must be smaller than max_words")
    words = text.split()
    if not words:
        return []
    step = max_words - overlap
    chunks = []
    for start in range(0, len(words), step):
        chunks.append(" ".join(words[start : start + max_words]))
        if start + max_words >= len(words):
            break
    return chunks


OffsetFn = Callable[[str], list[tuple[int, int]]]


def hf_offsets(tokenizer: Any) -> OffsetFn:
    """Character span of every token (no special tokens) from a Hugging Face fast tokenizer."""

    def offsets(text: str) -> list[tuple[int, int]]:
        enc = tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)
        return [tuple(o) for o in enc["offset_mapping"]]

    return offsets


def chunk_tokens(
    text: str,
    offsets: OffsetFn,
    max_tokens: int = CHUNK_TOKENS,
    overlap: int = OVERLAP_TOKENS,
) -> list[str]:
    """Overlapping windows of at most `max_tokens` tokens, cut from the original text at token
    boundaries (so no detokenisation artefacts)."""
    if overlap >= max_tokens:
        raise ValueError("overlap must be smaller than max_tokens")
    spans = offsets(text)
    if not spans:
        return []
    step = max_tokens - overlap
    chunks = []
    for start in range(0, len(spans), step):
        window = spans[start : start + max_tokens]
        chunks.append(text[window[0][0] : window[-1][1]].strip())
        if start + max_tokens >= len(spans):
            break
    return [c for c in chunks if c]


def make_tesseract_ocr(tesseract_cmd: str | None = None) -> Callable[[Path], str]:
    import pytesseract
    from PIL import Image

    if tesseract_cmd:
        pytesseract.pytesseract.tesseract_cmd = tesseract_cmd

    def ocr(image_path: Path) -> str:
        with Image.open(image_path) as img:
            return pytesseract.image_to_string(img, lang="eng")

    return ocr


def page_text(
    record: PageRecord,
    data_dir: Path,
    ocr: Callable[[Path], str],
    cache_dir: Path,
) -> tuple[str, TextSource]:
    """The text layer when there is one; otherwise OCR of the page image, cached on disk."""
    if record.has_text_layer:
        return record.text, "text_layer"
    cache = cache_dir / record.manual_id / f"{record.page_number:04d}.txt"
    if cache.is_file():
        return cache.read_text(encoding="utf-8"), "ocr"
    text = ocr(data_dir / record.image_path).strip()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(text, encoding="utf-8")
    return text, "ocr"


def build_chunks(
    records: Iterable[PageRecord],
    data_dir: Path,
    ocr: Callable[[Path], str],
    cache_dir: Path,
    splitter: Callable[[str], list[str]] = chunk_words,
) -> list[Chunk]:
    chunks: list[Chunk] = []
    for rec in records:
        text, source = page_text(rec, data_dir, ocr, cache_dir)
        for piece in splitter(text):
            chunks.append(
                Chunk(
                    manual_id=rec.manual_id, page_number=rec.page_number, text=piece, source=source
                )
            )
    return chunks


class OcrBaselineIndex:
    """In-memory dense index over chunks; pages are scored by their best chunk (max-pool)."""

    def __init__(self, chunks: list[Chunk], embeddings: np.ndarray, embedder: Embedder) -> None:
        if len(chunks) != embeddings.shape[0]:
            raise ValueError("one embedding per chunk is required")
        self.chunks = chunks
        self.embeddings = embeddings
        self.embedder = embedder
        self._manual = np.array([c.manual_id for c in chunks])

    @classmethod
    def build(cls, chunks: list[Chunk], embedder: Embedder) -> OcrBaselineIndex:
        return cls(chunks, embedder.embed_documents([c.text for c in chunks]), embedder)

    def search(
        self, query: str, top_k: int = 5, manual_id: str | None = None
    ) -> list[RetrievedPage]:
        scores = self.embeddings @ self.embedder.embed_query(query)
        if manual_id is not None:
            scores = np.where(self._manual == manual_id, scores, -np.inf)
        best: dict[tuple[str, int], float] = {}
        for i in np.argsort(-scores):
            if not np.isfinite(scores[i]):
                break
            c = self.chunks[i]
            key = (c.manual_id, c.page_number)
            if key not in best:
                best[key] = float(scores[i])  # sorted descending, so the first hit is the max
                if len(best) == top_k:
                    break
        return [RetrievedPage(manual_id=m, page_number=p, score=s) for (m, p), s in best.items()]

    def save(self, directory: Path, meta: dict[str, object] | None = None) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        np.save(directory / "embeddings.npy", self.embeddings)
        with (directory / "chunks.jsonl").open("w", encoding="utf-8", newline="\n") as f:
            for c in self.chunks:
                f.write(c.model_dump_json() + "\n")
        (directory / "meta.json").write_text(json.dumps(meta or {}, indent=2), encoding="utf-8")

    @classmethod
    def load(cls, directory: Path, embedder: Embedder) -> OcrBaselineIndex:
        with (directory / "chunks.jsonl").open(encoding="utf-8") as f:
            chunks = [Chunk.model_validate_json(line) for line in f if line.strip()]
        return cls(chunks, np.load(directory / "embeddings.npy"), embedder)


def index_dir(data_dir: Path) -> Path:
    return data_dir / "baseline"


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build", help="OCR, chunk and embed every page")
    q = sub.add_parser("query", help="top pages for a question")
    q.add_argument("text")
    q.add_argument("--top-k", type=int, default=5)
    q.add_argument("--manual-id")
    args = parser.parse_args()

    data_dir = settings.data_dir
    embedder = SentenceTransformerEmbedder(settings.ocr_embed_model)
    if args.cmd == "build":
        records = read_pages_jsonl(settings.pages_jsonl)
        ocr = make_tesseract_ocr(settings.tesseract_cmd)
        tok = embedder.model.tokenizer
        splitter = partial(chunk_tokens, offsets=hf_offsets(tok))
        chunks = build_chunks(records, data_dir, ocr, data_dir / "ocr", splitter)
        index = OcrBaselineIndex.build(chunks, embedder)
        lengths = np.array([len(tok(c.text)["input_ids"]) for c in chunks])
        meta = {
            "embed_model": settings.ocr_embed_model,
            "chunk_tokens": CHUNK_TOKENS,
            "overlap_tokens": OVERLAP_TOKENS,
            "pages": len(records),
            "chunks": len(chunks),
            "ocr_chunks": sum(c.source == "ocr" for c in chunks),
            "pages_without_chunks": len(records)
            - len({(c.manual_id, c.page_number) for c in chunks}),
            "chunk_tokens_median": int(np.median(lengths)),
            "chunk_tokens_p95": int(np.percentile(lengths, 95)),
            "chunks_over_512_tokens": int((lengths > 512).sum()),
        }
        index.save(index_dir(data_dir), meta)
        print(json.dumps(meta, indent=2))
    else:
        index = OcrBaselineIndex.load(index_dir(data_dir), embedder)
        for r in index.search(args.text, top_k=args.top_k, manual_id=args.manual_id):
            print(f"{r.score:.3f}  {r.manual_id}  p{r.page_number}")


if __name__ == "__main__":
    main()
