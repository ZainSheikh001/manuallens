# Learning log

One entry per phase: what was built, the concepts behind it, the measured result, and one interview question.

## Phase 0 — Setup (2026-12-21)

**Built.** Repository skeleton (PRD section 8), `pyproject.toml` with a `uv.lock`, typed settings in `src/manuallens/config.py`, `.env.example`, a Qdrant `docker-compose.yml`, `.gitignore` that keeps manuals and page images out of Git, and a GitHub Actions CI workflow (ruff lint + format check + pytest).

**Concepts.**
- *Lockfiles*: `uv.lock` pins every transitive dependency so an evaluation number can be reproduced months later; `uv sync --locked` in CI fails if the lock is stale.
- *Twelve-factor config*: everything that varies between laptop, CI and the deployed Space (keys, URLs, thresholds) comes from the environment, so the same image runs everywhere. `SecretStr` stops keys leaking into logs and reprs.
- *Data hygiene*: manuals are copyrighted, so only the manifest (pointers to official URLs) is versioned; the pipeline must be able to rebuild everything from it.

**Measured.** Qdrant v1.20.4 runs under Docker Compose; `/collections` answers and the dashboard returns HTTP 200. `ruff check` clean; 6/6 tests pass (defaults, env parsing, `.env` loading, empty-string handling, DPI validation, `.env.example` loads cleanly).

**Interview question (Phase 0).** *Why read the refusal threshold and model names from environment variables rather than hard-coding them?* Because they are experiment knobs (E7, E8): changing them must not require a code change, and the evaluation report records the config that produced each number.

## Phase 1 — Data (2026-12-21)

**Built.** `ingest/manifest.py` (typed manifest rows, page-range parsing, unique ids), `ingest/download.py` (verifies the `%PDF` header, skips existing files, writes atomically, records `downloaded_on`), `ingest/render.py` (150-DPI PNG per page, `PageRecord` JSONL, resumable). The approved corpus has 30 official manuals: 13 Daikin and 13 Fujitsu air-conditioner service manuals, plus 4 LG and Whirlpool washer owner's manuals.

**Concepts.**
- *Provenance*: each page traces back to an official URL and a download date, so the benchmark can be rebuilt and nothing copyrighted is committed.
- *Near-duplicate control*: two manual revisions shared 61% and 67% of their 8-word shingles (Jaccard), so one of each pair was dropped. Duplicate pages make "the correct page" ambiguous and inflate or deflate Recall.
- *Text-layer detection*: fewer than 20 characters means the page is effectively an image. The OCR baseline runs Tesseract there. Even with a text layer, a wiring diagram's text is a flat list of labels with no connectivity, which is the gap visual retrieval should close.
- *Page numbering*: citations use 1-based PDF indices, which often differ from the printed page number.

**Measured.**

| Source | Manuals | Pages | Pages without text layer |
| --- | --- | --- | --- |
| Daikin service manuals | 13 | 2,603 | 9 |
| Fujitsu service manuals | 13 | 409 | 12 |
| LG / Whirlpool washer manuals | 4 | 150 | 28 (24 from the scanned WM2077CW) |
| **Total** | **30** | **3,162** | **49 (1.5%)** |

Render time 315 s on CPU; 0.71 GB of PNG (224 KB per page). 29 tests pass.

**Interview question.** *Your corpus has a text layer on 98.5% of pages. Why would an OCR/text pipeline still fail on diagram questions?* Because extracted text keeps the labels but loses the layout: "CN11-1 RED" is present, but which component that wire connects to exists only in the drawing's geometry.

## Phase 2 — OCR baseline, and Phase 3 draft gold set (2026-12-21)

**Built.** `baseline/ocr_rag.py` (text layer or Tesseract OCR, token chunks, bge-small embeddings, page = best chunk), `eval/metrics.py` (Recall@k, nDCG, MRR, numeric exact match, bootstrap CIs), `eval/run_eval.py`, 52 draft gold questions, and a BM25 index over the same page text.

**Concepts.**
- *Max-pooling chunks to pages*: chunks are the embedding unit, pages are the citation unit; a page scores as its best chunk so both systems are ranked on the same thing.
- *Measure your assumptions*: the first build assumed 1.4 tokens per word. Service-manual text (part numbers, codes) is far denser: 19% of chunks overflowed the 512-token window and were silently truncated. Chunking by the model's own tokenizer fixed it (0 over limit).
- *Lexical vs dense*: on exact strings (E7, CN40, K10BO-1302WUE-C1) BM25 wins; a small dense model blurs them. RRF fuses ranks without calibrating scores.

**Measured (provisional, 45 unverified answerable questions, 95% bootstrap CIs).**

| System | Recall@5 | Recall@10 | nDCG@10 |
| --- | --- | --- | --- |
| OCR dense (bge-small) | 0.422 [0.267, 0.578] | 0.533 | 0.311 |
| BM25 | 0.667 [0.533, 0.800] | 0.733 | 0.492 |
| OCR dense + BM25 (RRF) | 0.556 [0.400, 0.689] | 0.756 | 0.516 |

Dense text retrieval is weakest on tables (0.31) and diagrams (0.25), the question types visual retrieval targets. The CIs overlap heavily at n = 45, so no conclusion yet.

**Interview question.** *Why can fusing a weak and a strong retriever with RRF lower Recall@5 but raise Recall@10?* RRF rewards agreement: a page ranked 1st by BM25 but absent from the dense list scores 1/61, while a page ranked 4th by both scores 2/64 and overtakes it. Strong single-system hits get pushed just below the cut-off, while the union of both lists lifts deeper recall.
