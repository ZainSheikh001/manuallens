"""Load page multivectors into a Qdrant collection that scores with MaxSim.

    uv run python -m manuallens.ingest.index            # create (if missing) and upsert
    uv run python -m manuallens.ingest.index --recreate # drop and rebuild

Each point is one page: a multivector (n_patches x 128) plus payload manual_id,
page_number, model and has_text_layer. Also prints the index size (needed before deploy).
"""

from __future__ import annotations

import argparse
import json
import uuid
from collections.abc import Iterable, Iterator
from pathlib import Path

import numpy as np
from qdrant_client import QdrantClient, models

from manuallens.config import get_settings
from manuallens.ingest.embed import page_embedding_path
from manuallens.ingest.render import PageRecord, read_pages_jsonl

POINT_NAMESPACE = uuid.UUID("5d0c7f3e-0c6a-4d9e-9a51-6f1f3b8a2c11")


def point_id(manual_id: str, page_number: int) -> str:
    """Deterministic id, so re-indexing overwrites instead of duplicating."""
    return str(uuid.uuid5(POINT_NAMESPACE, f"{manual_id}:{page_number}"))


def ensure_collection(
    client: QdrantClient, name: str, dim: int = 128, recreate: bool = False
) -> None:
    if recreate and client.collection_exists(name):
        client.delete_collection(name)
    if client.collection_exists(name):
        return
    client.create_collection(
        collection_name=name,
        vectors_config=models.VectorParams(
            size=dim,
            distance=models.Distance.DOT,  # vectors are L2-normalised, so DOT == cosine
            multivector_config=models.MultiVectorConfig(
                comparator=models.MultiVectorComparator.MAX_SIM
            ),
            # Brute-force MaxSim over ~3k pages is fast; an HNSW graph over every patch
            # vector would cost far more memory than it saves time at this scale.
            hnsw_config=models.HnswConfigDiff(m=0),
        ),
    )
    for field in ("manual_id", "model"):
        client.create_payload_index(name, field, models.PayloadSchemaType.KEYWORD)


def iter_points(
    records: Iterable[PageRecord], emb_dir: Path
) -> Iterator[tuple[models.PointStruct, int]]:
    for rec in records:
        path = page_embedding_path(emb_dir, rec.manual_id, rec.page_number)
        if not path.is_file():
            continue
        emb = np.load(path).astype(np.float32)
        yield (
            models.PointStruct(
                id=point_id(rec.manual_id, rec.page_number),
                vector=emb.tolist(),
                payload={
                    "manual_id": rec.manual_id,
                    "page_number": rec.page_number,
                    "model": rec.model,
                    "has_text_layer": rec.has_text_layer,
                    "image_path": rec.image_path,
                },
            ),
            emb.shape[0],
        )


def upsert_pages(
    client: QdrantClient,
    name: str,
    records: Iterable[PageRecord],
    emb_dir: Path,
    batch_size: int = 16,
) -> dict[str, int]:
    pages = vectors = 0
    batch: list[models.PointStruct] = []
    for point, n in iter_points(records, emb_dir):
        batch.append(point)
        pages += 1
        vectors += n
        if len(batch) == batch_size:
            client.upsert(name, batch, wait=True)
            batch = []
    if batch:
        client.upsert(name, batch, wait=True)
    return {"pages": pages, "vectors": vectors}


def index_size(pages: int, vectors: int, dim: int = 128) -> dict[str, float]:
    """Raw vector storage; Qdrant adds payload and bookkeeping on top."""
    return {
        "pages": pages,
        "vectors": vectors,
        "vectors_per_page": round(vectors / pages, 1) if pages else 0.0,
        "float32_gb": round(vectors * dim * 4 / 1e9, 3),
        "float16_gb": round(vectors * dim * 2 / 1e9, 3),
        "binary_gb": round(vectors * dim / 8 / 1e9, 3),
    }


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recreate", action="store_true")
    parser.add_argument("--batch-size", type=int, default=16)
    args = parser.parse_args()

    api_key = settings.qdrant_api_key.get_secret_value() if settings.qdrant_api_key else None
    client = QdrantClient(url=settings.qdrant_url, api_key=api_key, timeout=120)
    ensure_collection(client, settings.qdrant_collection, recreate=args.recreate)
    stats = upsert_pages(
        client,
        settings.qdrant_collection,
        read_pages_jsonl(settings.pages_jsonl),
        settings.embeddings_dir,
        batch_size=args.batch_size,
    )
    print(json.dumps(index_size(stats["pages"], stats["vectors"]), indent=2))


if __name__ == "__main__":
    main()
