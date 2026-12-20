# ManualLens

Multimodal RAG for equipment manuals. ManualLens searches **page images directly** with a late-interaction vision retriever (ColQwen), fuses it with BM25 for exact error codes and part numbers, and answers with a Gemini vision model that must cite the page it used — or refuse.

The headline result is a measured comparison against an OCR + dense-text baseline.

> Work in progress. See [docs/PRD.md](docs/PRD.md) for the full specification.

## Status

Phase 0 — setup.

## Local development

```powershell
uv sync
uv run ruff check .
uv run pytest
docker compose up -d qdrant   # dashboard: http://localhost:6333/dashboard
```

## Licensing note

Manuals are copyrighted by their manufacturers. This repository contains no manuals or page images, only `data/manifest.csv` pointing at the official sources.
