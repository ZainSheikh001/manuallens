"""Embed every page image (and the gold questions) with the visual retriever. Run on a GPU.

    uv run python -m manuallens.ingest.embed --batch-size 4
    uv run python -m manuallens.ingest.embed --queries-only

Output (never committed): <DATA_DIR>/embeddings/<model>/pages/<manual_id>/<page:04d>.npy
(float16, n_vectors x 128) and .../queries/<sha1>.npy. Resumable: existing files are skipped,
so a Kaggle session that times out can simply be rerun.
"""

from __future__ import annotations

import argparse
import json
import time
from collections.abc import Iterable
from pathlib import Path

import numpy as np

from manuallens.config import get_settings
from manuallens.ingest.render import PageRecord, read_pages_jsonl
from manuallens.retrieve.encoder import MultiVectorEncoderLike, query_key


def page_embedding_path(emb_dir: Path, manual_id: str, page_number: int) -> Path:
    return emb_dir / "pages" / manual_id / f"{page_number:04d}.npy"


def _save(path: Path, arr: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part.npy")
    np.save(tmp, arr.astype(np.float16))
    tmp.replace(path)


def embed_pages(
    records: Iterable[PageRecord],
    data_dir: Path,
    emb_dir: Path,
    encoder: MultiVectorEncoderLike,
    batch_size: int = 4,
    limit: int | None = None,
) -> dict[str, int]:
    todo = [
        r for r in records if not page_embedding_path(emb_dir, r.manual_id, r.page_number).is_file()
    ]
    if limit is not None:
        todo = todo[:limit]
    vectors = 0
    t0 = time.perf_counter()
    for i in range(0, len(todo), batch_size):
        batch = todo[i : i + batch_size]
        embs = encoder.encode_images([data_dir / r.image_path for r in batch])
        for rec, emb in zip(batch, embs, strict=True):
            _save(page_embedding_path(emb_dir, rec.manual_id, rec.page_number), emb)
            vectors += emb.shape[0]
        done = i + len(batch)
        if done % (batch_size * 25) < batch_size or done == len(todo):
            rate = done / (time.perf_counter() - t0)
            print(f"  {done}/{len(todo)} pages, {rate:.2f} pages/s", flush=True)
    return {"embedded": len(todo), "vectors": vectors}


def embed_queries(questions: Iterable[str], emb_dir: Path, encoder: MultiVectorEncoderLike) -> int:
    todo = [
        q
        for q in dict.fromkeys(questions)
        if not (emb_dir / "queries" / f"{query_key(q)}.npy").is_file()
    ]
    for q, emb in zip(todo, encoder.encode_queries(todo) if todo else [], strict=True):
        _save(emb_dir / "queries" / f"{query_key(q)}.npy", emb)
    return len(todo)


def gold_question_texts(path: Path) -> list[str]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line)["question"] for line in f if line.strip()]


def main() -> None:
    from manuallens.retrieve.encoder import ColQwenEncoder

    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--limit", type=int, help="embed at most N new pages (smoke test)")
    parser.add_argument("--gold", type=Path, default=settings.data_dir / "gold" / "questions.jsonl")
    parser.add_argument("--queries-only", action="store_true")
    args = parser.parse_args()

    emb_dir = settings.embeddings_dir
    encoder = ColQwenEncoder(settings.visual_model, batch_size=args.batch_size)
    print(f"model {settings.visual_model} on {encoder.device}; writing to {emb_dir}")
    if args.gold.is_file():
        n = embed_queries(gold_question_texts(args.gold), emb_dir, encoder)
        print(f"queries embedded: {n}")
    if not args.queries_only:
        stats = embed_pages(
            read_pages_jsonl(settings.pages_jsonl),
            settings.data_dir,
            emb_dir,
            encoder,
            batch_size=args.batch_size,
            limit=args.limit,
        )
        print(json.dumps(stats))


if __name__ == "__main__":
    main()
