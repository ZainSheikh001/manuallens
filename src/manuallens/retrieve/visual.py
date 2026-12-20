"""Visual page retrieval: encode the query into token vectors, MaxSim-search Qdrant."""

from __future__ import annotations

from typing import Any

from qdrant_client import QdrantClient, models

from manuallens.config import Settings
from manuallens.retrieve.encoder import CachedQueryEncoder, MultiVectorQueryEncoder
from manuallens.retrieve.types import RetrievedPage


class VisualRetriever:
    def __init__(
        self, client: QdrantClient, collection: str, encoder: MultiVectorQueryEncoder
    ) -> None:
        self.client = client
        self.collection = collection
        self.encoder = encoder

    def search(
        self, query: str, top_k: int = 5, manual_id: str | None = None
    ) -> list[RetrievedPage]:
        qvec = self.encoder.encode_queries([query])[0].astype("float32")
        flt = (
            models.Filter(
                must=[
                    models.FieldCondition(key="manual_id", match=models.MatchValue(value=manual_id))
                ]
            )
            if manual_id
            else None
        )
        res = self.client.query_points(
            self.collection,
            query=qvec.tolist(),
            query_filter=flt,
            limit=top_k,
            with_payload=["manual_id", "page_number"],
        )
        return [
            RetrievedPage(
                manual_id=p.payload["manual_id"],
                page_number=int(p.payload["page_number"]),
                score=float(p.score),
            )
            for p in res.points
            if p.payload
        ]


def qdrant_client(settings: Settings) -> QdrantClient:
    api_key = settings.qdrant_api_key.get_secret_value() if settings.qdrant_api_key else None
    return QdrantClient(url=settings.qdrant_url, api_key=api_key, timeout=60)


def load_visual_system(name: str, settings: Settings) -> tuple[VisualRetriever, dict[str, Any]]:
    """Used by eval/run_eval.py. Query vectors come from the cache written on the GPU box;
    a cache miss loads ColQwen locally (slow on CPU, needs ~5 GB RAM)."""
    if name != "visual":
        raise NotImplementedError(f"{name!r} arrives in phase 6 (BM25 + RRF)")

    def live() -> MultiVectorQueryEncoder:
        from manuallens.retrieve.encoder import ColQwenEncoder

        return ColQwenEncoder(settings.visual_model)

    encoder = CachedQueryEncoder(settings.embeddings_dir / "queries", fallback_factory=live)
    client = qdrant_client(settings)
    info = client.get_collection(settings.qdrant_collection)
    config = {
        "system": "visual",
        "visual_model": settings.visual_model,
        "collection": settings.qdrant_collection,
        "points": info.points_count,
        "comparator": "MAX_SIM",
    }
    return VisualRetriever(client, settings.qdrant_collection, encoder), config
