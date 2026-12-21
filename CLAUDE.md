# ManualLens — working notes for Claude

Multimodal RAG over equipment manuals: page images embedded with ColQwen (late interaction / MaxSim) + BM25, answered by Gemini with mandatory page citations, benchmarked against an OCR + dense-text baseline. Full spec: [docs/PRD.md](docs/PRD.md). Learning log: [docs/learning-log.md](docs/learning-log.md).

## Rules (summary of PRD section 0 and 2)

- Work phase by phase (PRD section 12). Do not start a phase before the previous exit criterion is met and reported.
- STOP and ask the owner at every STOP point (accounts, keys, manual choice, gold-answer verification, config decisions).
- Before each phase: a concept brief under 200 words. After each phase: summary, measured result, one interview question, and a learning-log entry.
- Verify, don't assume: run code, tests and evals. Never report a metric that was not computed. If a library API differs from the PRD, check current docs, adapt, and say what changed.
- Commit after every working step; branch `main`.
- **Evaluation first**: harness + first 50 gold questions exist before the main system (phase 3). Every experiment writes a report to `eval/reports/`. No change kept unless measured.
- **The OCR baseline must always keep working.**
- **No LangChain or LlamaIndex.**
- **Never commit manuals**: PDFs and page images stay out of Git. Only `data/manifest.csv` and scripts. Official manuals only.
- **One LLM key: Gemini.** Keys only in `.env`; model names from env vars.
- **Safety**: every numeric value cited; refuse when unsupported; UI shows confirm-against-manual notice.
- **Code quality**: Python 3.11+, type hints, `ruff` clean, `pytest` for every module, small commits.
- **Cost control**: disk-cache every LLM response (model + prompt + image hashes); 20-question smoke set during dev, full set only at milestones; remind owner to set a Google AI Studio spending limit.
- Cut order if short on time: FR-13, FR-14, E3, blog post. Never cut the OCR baseline or gold set.

## Current status

- **Phase:** 2 complete; 3 waiting on owner verification of the 52 draft gold questions; code for 4, 6 and 7 written and tested but not yet run on real data (2026-12-21).
- **Docker:** Docker Desktop 4.103 on WSL 2. `docker compose up -d qdrant` runs Qdrant v1.20.4 (pinned); dashboard at http://localhost:6333/dashboard returns 200.
- **GitHub:** https://github.com/ZainSheikh001/manuallens (public). Commits use `ZainSheikh001 <ZainSheikh001@users.noreply.github.com>` so the owner's email stays private. The credential manager has the sign-in, so `git push` works.
- **Decisions (owner delegated them to Claude, 2026-12-21):**
  - Category: home appliances, focused on washing machines and air conditioners; prefer service/installation manuals.
  - GPU: the local MX550 (2 GB) is too small, so ColQwen indexing runs on Kaggle.
  - Owner experience: not stated; pitch briefs at beginner-to-intermediate level.
- **Toolchain (installed via winget):** git 2.56, uv 0.14, Node 26 LTS, Python 3.12.10 (user scope). Set `UV_PYTHON_DOWNLOADS=never` so uv uses that Python. In a new shell, refresh PATH from the registry if the tools aren't found.
- **Phase 1 complete (2026-12-21).** `uv run python -m manuallens.ingest.download` fetched all 30 PDFs. `uv run python -m manuallens.ingest.render` wrote 3,162 PNGs (150 DPI, 0.71 GB, about 5 min on CPU) and `data/pages.jsonl`. 49 pages (1.5%) have no text layer, 24 of them from the scanned LG WM2077CW. **Page numbers are PDF page indices (1-based), not the numbers printed on the page.** Gold `gold_pages` must use PDF indices. Next: Phase 2 (OCR baseline).
- **Manifest notes:** the approved `data/manifest.csv` lists 30 official manuals, about 3,160 English pages: 13 Daikin North America service manuals (cdn.daikincloud.io), 13 Fujitsu General Australia service manuals (helpdesk attachment URLs that redirect to signed links) and 4 washer owner's manuals (LG, Whirlpool). Pages were measured with a probe script in the scratchpad. Proposed manifest change: an extra `pages` column (e.g. `1-41`) keeps only the English range of bilingual manuals. Dropped as near-duplicates (8-word shingle Jaccard): Daikin SkyAir SiUS281811E (0.61 vs the EB revision) and DAMA-SM-23-021 (0.67 vs DAMA-SM-23-006).
- **API notes:** PyMuPDF's `fitz` import is deprecated; use `import pymupdf`.
- **Phase 2 complete.** OCR baseline (`baseline/ocr_rag.py`): text layer, else Tesseract 5.4 (cached in `data/ocr/`); 500-token chunks with 50 overlap counted by the bge tokenizer (the first word-based build overflowed 512 tokens on 19% of chunks); `BAAI/bge-small-en-v1.5` on CPU; page score = best chunk. 4,835 chunks, build ~17 min.
- **Phase 3 (draft).** `eval/draft_gold.py` writes `data/gold/questions.jsonl`: 52 questions (11 error_code, 13 table, 8 diagram, 13 text, 7 unanswerable), 32 dev / 20 test, 20 smoke, all `verified=false`. Run: `uv run python -m eval.run_eval --system {ocr,bm25,ocr_hybrid,visual,hybrid} --split {smoke,dev,test,all}`. Provisional Recall@5 on the 45 answerable: OCR dense 0.422, BM25 0.667, OCR+BM25 RRF 0.556 (R@10 0.756). Reports in `eval/reports/draft50_*`.
- **Phase 4 (code ready).** Visual model `vidore/colqwen2-v1.0` loaded via sentence-transformers `MultiVectorEncoder` (keeps the training-time "Query: " prefix; colpali-engine ≥0.3.13 drops it), image-patch tokens only. Laptop RAM (7.7 GB) is too small, so `notebooks/embed_on_kaggle.ipynb` embeds pages AND gold queries; local eval reads cached query vectors. Then `uv run python -m manuallens.ingest.index` loads Qdrant (MAX_SIM, DOT, hnsw m=0).
- **Phases 6–7 (code ready, untested against Gemini).** BM25 + RRF + router, `generate/answer.py` (3 refusal gates), Gemini client with disk cache (`llm_cache/`), FastAPI (`uvicorn manuallens.api.app:build_app --factory`), Next.js 16.5 site in `web/` (`NEXT_PUBLIC_API_URL`). Prices for cost tracking are not set yet.
- **Waiting on owner:** verify gold questions; run the Kaggle notebook and unzip `embeddings.zip` into `data/`; Gemini key + spending limit.
- **Checks:** ruff clean; pytest 89 passed; `next build` passes.
