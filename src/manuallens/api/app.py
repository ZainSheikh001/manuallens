"""HTTP API. `create_app(deps)` takes its dependencies so tests run without models or keys;
`build_app()` wires the real ones from the environment.

    uv run uvicorn manuallens.api.app:build_app --factory --port 8000
"""

from __future__ import annotations

import re
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field

from manuallens.generate.answer import SAFETY_NOTICE, Answer, AnswerService
from manuallens.generate.llm import LLMClient

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp"}
_MANUAL_ID = re.compile(r"^[a-z0-9_]{1,64}$")

DESCRIBE_PROMPT = """Describe the appliance part in this photo for searching service manuals.
Name the part (e.g. drain pump filter, indoor unit control PCB, remote control), any visible
labels, codes, connector names or model numbers, and the appliance type. One or two sentences,
no speculation beyond what is visible."""


@dataclass
class Deps:
    service: AnswerService
    llm: LLMClient
    page_png: Callable[[str, int], bytes]
    manuals: list[dict[str, str]]
    origins: list[str]
    rate_per_minute: int = 20


class QueryIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    manual_id: str | None = Field(default=None, pattern=r"^[a-z0-9_]{1,64}$")


class RateLimiter:
    """Sliding one-minute window per client IP (in memory; one API process)."""

    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()

    def __call__(self, request: Request) -> None:
        ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with self.lock:
            q = self.hits[ip]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.per_minute:
                raise HTTPException(429, "Too many requests; try again in a minute.")
            q.append(now)


def answer_json(a: Answer, query: str, description: str | None = None) -> dict[str, Any]:
    return {
        "status": a.status,
        "answer": a.answer,
        "refusal_reason": a.refusal_reason,
        "citations": [
            {
                "manual_id": c.manual_id,
                "page_number": c.page_number,
                "image_url": f"/pages/{c.manual_id}/{c.page_number}",
            }
            for c in a.citations
        ],
        "retrieved": [
            {"manual_id": p.manual_id, "page_number": p.page_number, "score": round(p.score, 4)}
            for p in a.pages
        ],
        "query": query,
        "photo_description": description,
        "usage": {
            "input_tokens": a.usage.input_tokens,
            "output_tokens": a.usage.output_tokens,
            "cost_usd": round(a.usage.cost_usd, 6),
        },
        "timings_ms": {k: round(v, 1) for k, v in a.timings_ms.items()},
        "model": a.model,
        "safety_notice": SAFETY_NOTICE,
    }


def create_app(deps: Deps) -> FastAPI:
    app = FastAPI(title="ManualLens API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=deps.origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    limit = RateLimiter(deps.rate_per_minute)
    known = {m["manual_id"] for m in deps.manuals}

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/manuals")
    def manuals() -> list[dict[str, str]]:
        return deps.manuals

    @app.get("/pages/{manual_id}/{page_number}")
    def page(manual_id: str, page_number: int) -> Response:
        if not _MANUAL_ID.match(manual_id) or manual_id not in known or page_number < 1:
            raise HTTPException(404, "page not found")
        try:
            png = deps.page_png(manual_id, page_number)
        except FileNotFoundError as err:
            raise HTTPException(404, "page not found") from err
        return Response(
            png, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"}
        )

    @app.post("/query", dependencies=[Depends(limit)])
    def query(body: QueryIn) -> dict[str, Any]:
        if body.manual_id and body.manual_id not in known:
            raise HTTPException(422, "unknown manual_id")
        return answer_json(deps.service.answer(body.question, body.manual_id), body.question)

    @app.post("/query/photo", dependencies=[Depends(limit)])
    async def query_photo(
        photo: UploadFile = File(...),  # noqa: B008
        question: str = Form(default="", max_length=500),
        manual_id: str | None = Form(default=None),
    ) -> dict[str, Any]:
        if photo.content_type not in PHOTO_TYPES:
            raise HTTPException(415, "photo must be JPEG, PNG or WebP")
        data = await photo.read(MAX_UPLOAD_BYTES + 1)
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "photo must be 5 MB or smaller")
        if manual_id and manual_id not in known:
            raise HTTPException(422, "unknown manual_id")
        described = deps.llm.generate(DESCRIBE_PROMPT, [data]).text.strip()
        search_text = f"{question.strip()} {described}".strip()
        result = deps.service.answer(search_text, manual_id or None)
        return answer_json(result, search_text, description=described)

    return app


def build_app() -> FastAPI:  # pragma: no cover - needs models, Qdrant and a key
    from manuallens.config import get_settings
    from manuallens.generate.llm import GeminiClient
    from manuallens.ingest.manifest import read_manifest
    from manuallens.ingest.render import read_pages_jsonl
    from manuallens.retrieve.bm25 import BM25Index, page_texts
    from manuallens.retrieve.fusion import HybridRetriever
    from manuallens.retrieve.visual import load_visual_system

    s = get_settings()
    if not (s.gemini_api_key and s.gemini_answer_model):
        raise RuntimeError("set GEMINI_API_KEY and GEMINI_ANSWER_MODEL in .env")
    llm = GeminiClient(
        s.gemini_api_key.get_secret_value(), s.gemini_answer_model, cache_dir=Path("llm_cache")
    )
    visual, _ = load_visual_system("visual", s)
    keyword = BM25Index(page_texts(read_pages_jsonl(s.pages_jsonl), s.data_dir / "ocr"))
    entries = read_manifest(s.manifest_path)

    def page_png(manual_id: str, page_number: int) -> bytes:
        return (s.pages_dir / manual_id / f"{page_number:04d}.png").read_bytes()

    service = AnswerService(
        HybridRetriever(visual, keyword),
        llm,
        page_png,
        {e.manual_id: f"{e.brand} {e.model}" for e in entries},
        s.refusal_threshold,
    )
    manuals = [
        {
            "manual_id": e.manual_id,
            "title": e.title,
            "brand": e.brand,
            "model": e.model,
            "category": e.category,
        }
        for e in entries
    ]
    return create_app(Deps(service, llm, page_png, manuals, s.origins))
