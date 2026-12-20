# ManualLens — Product Requirements Document

ManualLens is a multimodal RAG system for equipment manuals, built from an empty folder to a deployed public website. This document is the complete specification.

---

## 0. How to work

1. Write this specification to `docs/PRD.md` and keep `CLAUDE.md` with a summary of the rules in section 2 and a "Current status" section. Update "Current status" at the end of every phase so a new session can resume.
2. **Work phase by phase** (section 12). Each phase has deliverables and an exit criterion. Do not start a phase until the previous exit criterion is met and reported.
3. **Stop and ask at every point marked STOP.** These are things only the owner can do (accounts, keys, choosing manuals, verifying gold answers) or decisions the owner must approve. Say exactly what to do, step by step, then wait.
4. **Teach as you build.** Before each phase, give a short brief (under 200 words) of the concepts involved and why they matter. After each phase, summarise what was built, the measured result, and one interview question the owner should be able to answer about it. Add a learning-log entry to `docs/learning-log.md`.
5. **Verify, don't assume.** Run the code, run the tests, run the evaluation. Never report a metric that was not computed. If a library API differs from what this document assumes, check the current docs and adapt, and say what changed.
6. **Commit after every working step** with a clear message. Use a `main` branch and push to GitHub once the repository exists.
7. If something in this specification turns out to be impossible or a bad idea (a free tier limit, a library change), stop, explain the problem and the options, and let the owner choose.

---

## 1. Product summary

ManualLens answers repair questions from equipment manuals by **searching page images directly**, so wiring diagrams, torque tables and exploded views are retrievable. A technician types a question, enters an error code, or uploads a photo of a part, and gets the procedure, the exact values, and the cited source page shown beside the answer.

**Problem.** Manuals run to hundreds of pages, and the information a technician needs most sits in diagrams and tables. Standard RAG extracts text with OCR first, which scrambles tables and discards drawings, so those pages are never found.

**Approach.** Embed each page as an image with a late-interaction vision retriever (ColQwen family, ColPali-style), combine it with BM25 keyword search for exact codes, and answer with a vision LLM that must cite the page it used and refuse when the pages do not support an answer.

**Purpose.** A portfolio project for AI Engineering roles. The headline result is a measured comparison against an OCR baseline.

**Users.** Repair technicians and mechanics (primary); owners doing their own maintenance and trainees (secondary).

| Use case | Example input | Expected output |
| --- | --- | --- |
| Look up a specification | "Torque for the cylinder head bolts" | Value with units, sequence if given, cited page |
| Decode an error code | "E24" | Meaning, causes, check procedure, cited page |
| Find a procedure | "How do I replace the drain pump?" | Numbered steps, exploded-view page shown |
| Read a diagram | "Which wire goes to the ignition coil?" | Answer with the wiring diagram page shown |
| Identify a part from a photo | Photo of a component | Part name, its diagram page, related procedures |
| Unsupported question | A model not in the corpus | Clear refusal |

---

## 2. Project rules

- **Evaluation first.** The evaluation harness and the first 50 gold questions exist before the main system is built (phase 3). After that, no change is kept unless it was measured, and every experiment writes a report to `eval/reports/`.
- **The OCR baseline must always keep working.** The comparison is the result.
- **No LangChain or LlamaIndex.** Write the pipeline directly.
- **Never commit manuals.** PDFs and rendered page images stay out of Git. Commit only `data/manifest.csv` and scripts. Use officially published manuals only.
- **One LLM API key: Google Gemini.** Keys live in `.env` only, never in code, logs or commits. Model names come from environment variables.
- **Safety.** Every numeric value in an answer carries a page citation. The system refuses when the manuals do not support an answer. The UI shows a notice to confirm values against the manual before acting.
- **Code quality.** Python 3.11+, type hints everywhere, `ruff` clean, `pytest` tests for every module, small commits.
- **Cost control.** Cache every LLM response on disk keyed by model, prompt and image hashes. Use a 20-question smoke set during development and the full set only at milestones. Remind the owner to set a spending limit in Google AI Studio.

---

## 3. Goals, non-goals and success metrics

**Goals**
- Retrieve the correct manual page for text, table, diagram and error-code questions.
- Answer with exact values and a page citation; refuse when unsupported.
- Accept a photo of a part as a query.
- Publish a reproducible benchmark against an OCR baseline.
- Ship a public website on Vercel, a GitHub repository and a results write-up in the README.

**Non-goals:** fine-tuning a retrieval model; video or AR guidance; a mobile app; user accounts or multi-tenancy; more than one equipment category; non-English manuals; multi-turn diagnosis; answer-region highlighting; uploading your own manual; voice input.

**Success metrics** (initial targets; revise after the baseline is measured)

| Metric | Target | Measured on |
| --- | --- | --- |
| Page Recall@5, all questions | ≥ 85% | Gold test set |
| Recall@5 gain over OCR baseline, diagram and table questions | ≥ 15 points | Gold subset |
| Numeric exact match (torque, clearances, part numbers) | ≥ 90% when the correct page is retrieved | Numeric subset |
| Citation correctness | ≥ 95% | Answered questions |
| Correct refusal on unanswerable questions | ≥ 80% | 30 unanswerable questions |
| Photo query Recall@5 | ≥ 60% | 40 photo queries |
| End-to-end latency, p95 | ≤ 8 s | Deployed system |
| Cost per query | ≤ USD 0.02 | Deployed system |

---

## 4. Functional requirements

P0 = needed for a working demo, P1 = full v1, P2 = if time allows.

| ID | Requirement | Priority |
| --- | --- | --- |
| FR-1 | Render each PDF page to an image and store it with manual, model and page-number metadata | P0 |
| FR-2 | Embed every page image with a late-interaction vision model and store the multivectors | P0 |
| FR-3 | Return the top-k pages for a text query using late-interaction (MaxSim) scoring | P0 |
| FR-4 | Send the top pages as images to a vision LLM and return an answer | P0 |
| FR-5 | Every answer cites manual and page; the UI shows the cited page | P0 |
| FR-6 | Refuse when the top retrieval score is below a threshold or the LLM finds no support | P0 |
| FR-7 | Extract page text and build a BM25 index for error codes and part numbers | P1 |
| FR-8 | Route each query as text, error code or photo; merge visual and BM25 results with reciprocal rank fusion | P1 |
| FR-9 | Accept a photo, have the vision LLM describe the part, search with that description | P1 |
| FR-10 | Filter retrieval by manual or model | P1 |
| FR-11 | Log every query: retrieved pages, scores, latency, tokens, cost | P1 |
| FR-12 | Run the whole gold set from one command and write a report | P1 |
| FR-13 | Crop figures from pages, embed them, match photos to figures directly | P2 |
| FR-14 | Rerank the top 20 pages with the vision LLM before answering | P2 |
| FR-15 | Quantize the index and report the accuracy and storage trade-off | P2 |

---

## 5. Architecture

Offline indexing runs once per manual. The query path runs on every question. Two stores join them.

```text
INDEXING (once per manual)
  Manual PDFs
    -> render pages to PNG + extract text (PyMuPDF)
    -> embed each page image into patch vectors (ColQwen, on a GPU)
         |                                   |
         v                                   v
STORES
  Search indexes                        Page store
    Qdrant: one multivector per page      page images + metadata
    BM25: page text, for codes/parts      (manual, model, page number)
         |                                   |
         v                                   v
QUERY TIME
  Query router -> Retriever ------------------> Answer model
  text / code /   visual search + BM25,         Gemini vision model reads
  photo (photos   merged with RRF; refusal      the top 3 page images and
  described by    check on the top score        answers with citations
  Gemini first)
```

**Query flow**
1. Router classifies input: text question, error code (regex such as `^[A-Z]{0,3}-?\d{1,4}$` or a question containing one), or photo. A photo is first described by Gemini, and the description becomes the query.
2. Retriever encodes the query with ColQwen, runs MaxSim search in Qdrant (with optional `manual_id` filter), runs BM25 on page text, and merges the rankings with reciprocal rank fusion (k = 60).
3. If the top visual score is below the refusal threshold (tuned in experiment E7), return a refusal without calling the LLM.
4. Otherwise send the top 3 page images to Gemini with a prompt requiring JSON output: `answer`, `citations` (manual_id and page for every claim), `supported` (boolean). If `supported` is false, return a refusal.
5. API returns the answer, citations, timings and cost. The website shows the cited page beside the answer.

**Design decisions**
- The retrieval unit is the page, not text chunks, so layout, tables and drawings stay intact.
- BM25 runs alongside visual search because codes and part numbers need exact matching.
- The LLM client is a small interface (`generate(prompt, images, json_schema) -> result, usage`) with a Gemini implementation, so models can be compared by changing an environment variable.
- The OCR baseline uses the same API shape and the same evaluation harness, so comparisons are like for like.

---

## 6. Tech stack

| Layer | Choice |
| --- | --- |
| Language and tooling | Python 3.11+, uv, ruff, pytest |
| PDF rendering and text | PyMuPDF, Pillow |
| Deep learning | PyTorch, Hugging Face Transformers |
| Visual retriever | ColQwen2 or ColQwen2.5 via `colpali-engine` (check the current model cards and pick a permissively licensed checkpoint) |
| Vector database | Qdrant: local Docker in development, Qdrant Cloud free tier in production; multivector collection with `MAX_SIM` comparator |
| Keyword search | `rank-bm25` (or Qdrant sparse vectors) |
| OCR baseline | PyMuPDF text where a text layer exists, Tesseract (`pytesseract`) for scanned pages; chunking; `sentence-transformers` dense embeddings |
| LLM (one key) | Google Gemini via the official `google-genai` SDK. `GEMINI_ANSWER_MODEL` = a Flash-Lite model for answers and photo descriptions; `GEMINI_JUDGE_MODEL` = a Flash model for evaluation judging. Check current model names and prices in Google AI Studio |
| Numerics and data | NumPy, pandas |
| Backend | FastAPI, Pydantic, Uvicorn |
| Frontend | Next.js (App Router), React, TypeScript, Tailwind CSS |
| Tracing | Structured JSON logs per query (FR-11); Langfuse optional |
| Containers | Docker, Docker Compose |
| CI | GitHub Actions: ruff, pytest, smoke evaluation |
| GPU for indexing | Google Colab or Kaggle (unless a local GPU with ≥ 8 GB VRAM is available) |

---

## 7. Deployment architecture

| Piece | Host | Notes |
| --- | --- | --- |
| Website (Next.js, `web/`) | **Vercel** | Free tier. Env var `NEXT_PUBLIC_API_URL` points at the backend |
| Python API + ColQwen query encoder (`src/`) | **Hugging Face Spaces (Docker SDK)**; fall back to Modal if CPU latency is too high | The model needs PyTorch and several GB of RAM, which does not fit Vercel serverless functions |
| Vector index | **Qdrant Cloud** free cluster | Check the free-tier size against the index size (section 9) before uploading |
| Page images | Served by the backend from the Space's storage at `GET /pages/{manual_id}/{page}` | Not in the Git repository |
| LLM | Gemini API | Key in backend secrets only, never in the frontend |

Security for the public deployment: CORS restricted to the Vercel domain; per-IP rate limiting on `/query`; uploads limited to 5 MB, JPEG/PNG/WebP only, processed in memory and never stored.

---

## 8. Repository structure

```text
manuallens/
  CLAUDE.md
  README.md
  pyproject.toml
  docker-compose.yml          # qdrant + api for local development
  Dockerfile                  # backend image (also used by the HF Space)
  .env.example
  .gitignore
  data/
    manifest.csv              # manual_id,title,brand,model,category,source_url,downloaded_on
    gold/questions.jsonl      # gold test set
    gold/photos/              # photo queries
  docs/
    PRD.md
    learning-log.md
  notebooks/
    embed_on_colab.ipynb      # GPU indexing job
    exercises/                # small NumPy versions: recall/nDCG, MaxSim, BM25+RRF, bootstrap CI, binary quantization
  src/manuallens/
    config.py                 # pydantic-settings, all settings from env
    ingest/
      download.py             # fetch manuals from the manifest, verify %PDF header, skip existing
      render.py               # PDF -> PNG pages + pages.jsonl (PageRecord)
      embed.py                # ColQwen page embeddings (batched, resumable)
      index.py                # create Qdrant collection, upsert multivectors, build BM25
    retrieve/
      encoder.py              # ColQwen query encoder (loaded once)
      visual.py               # Qdrant MaxSim search with filters
      keyword.py              # BM25 search
      fusion.py               # reciprocal rank fusion
      router.py               # text / error code / photo
      photo.py                # photo description; FR-13 figure matching
    generate/
      llm.py                  # provider interface + Gemini implementation + disk cache + retries
      answer.py               # prompt, JSON parsing, citation check, refusal
      prompts.py
    baseline/
      ocr_rag.py              # OCR + chunking + dense retrieval, same interface as the main retriever
    api/
      main.py                 # FastAPI app, CORS, rate limit
      schemas.py
    observability.py          # per-query JSON logging: pages, scores, latency, tokens, cost
  eval/
    run_eval.py               # one command: --system {visual,hybrid,ocr} --split {smoke,dev,test,all}
    metrics.py                # Recall@k, nDCG@10, exact match, citation accuracy, refusal rates, bootstrap CI
    judge.py                  # LLM judge for procedural answers
    reports/                  # one markdown + JSON report per run, with config and git commit hash
  web/                        # Next.js app (Vercel)
  tests/
  .github/workflows/ci.yml
```

---

## 9. Data plan

**Corpus.** One equipment category, 20–30 manuals, 3,000–5,000 pages, English. Default category: **home appliances** (washing machines, air conditioners, refrigerators), because manufacturers publish these manuals openly. Rendering: 150 DPI PNG.

`PageRecord` fields: `manual_id`, `page_number` (1-based), `image_path`, `text` (stripped), `width`, `height`, `has_text_layer` (text length ≥ 20 characters).

**Index size check.** Late interaction stores roughly 700–1,000 vectors of 128 dimensions per page. Before phase 9, compute the real index size, compare it with the Qdrant Cloud free-tier limit, and propose a fix if it does not fit (binary quantization with originals on disk, row/column mean-pooled prefetch vectors, or a smaller corpus). STOP and let the owner choose.

**Gold test set** (`data/gold/questions.jsonl`). Fields: `id`, `question`, `type`, `manual_id`, `gold_pages` (list), `reference_answer`, `numeric_values` (list of strings with units, may be empty), `split` (`dev` or `test`), `photo_path` (photo questions only).

| Type | Count |
| --- | --- |
| text | 40 |
| table | 50 |
| diagram (exploded views, wiring) | 50 |
| error_code | 30 |
| unanswerable | 30 |
| photo | 40 |

Candidate questions may be drafted from page content to save time, but **every question must be verified by the owner** (STOP). Rephrase questions so they do not copy the manual's wording. Hold out 50 text-type questions as `test`; tune thresholds and prompts only on `dev`. The smoke set is a fixed 20-question subset of `dev` covering every type.

---

## 10. Evaluation plan

**Three levels**, reported separately so failures can be attributed:
1. Retrieval: Recall@1, Recall@5, nDCG@10 at page level.
2. Answering given retrieved pages: numeric exact match (normalise units and spacing), citation correctness (cited page is in `gold_pages` and contains the value), LLM-judge correctness for procedural answers (judge model ≠ answer model; spot-check 30 judgments by hand with the owner).
3. End to end: refusal rate on unanswerable questions, false-refusal rate on answerable ones, p50 and p95 latency, cost per query, index size per page.

**Every report** includes per-type breakdowns, bootstrap 95% confidence intervals (1,000 resamples, fixed seed) for headline metrics, the configuration, and the git commit hash. After each full run, list 20 failures and label each: wrong page retrieved, right page but misread, value in a diagram missed, ambiguous question, wrong refusal. Summarise the counts.

**Experiments**

| ID | Question | Compared |
| --- | --- | --- |
| E1 | Does visual retrieval beat OCR? | OCR + dense text baseline vs ColQwen pages |
| E2 | Does BM25 help exact codes? | Visual only vs visual + BM25 fusion |
| E3 | Does a newer retriever help? | ColQwen vs one newer ViDoRe-leaderboard model |
| E4 | What does compression cost? | Full precision vs scalar vs binary quantization |
| E5 | Does reranking help? | Top 3 direct vs top 20 reranked by Gemini |
| E6 | Which photo approach works? | Describe-then-search vs figure-crop matching |
| E7 | Where is the refusal threshold? | Threshold sweep vs both refusal rates |
| E8 | Which Gemini model to answer with? | Flash-Lite vs Flash on cost and numeric exact match |

**Regression gate.** CI runs the smoke set and fails if Recall@5 drops more than 5 points below the last committed `eval/reports/baseline_smoke.json`. Retrieval-only smoke runs need no LLM calls; skip LLM metrics in CI if no key is configured.

---

## 11. API contract and website

**Endpoints**

| Endpoint | Input | Output |
| --- | --- | --- |
| `POST /query` | multipart: `question` (text) and/or `image` (file), optional `manual_id`, optional `top_k` (default 5) | `{answer, refused, refusal_reason, citations: [{manual_id, page, score, image_url}], query_type, latency_ms: {retrieval, generation, total}, cost_usd}` |
| `GET /pages/{manual_id}/{page}` | path | PNG image |
| `GET /manuals` | none | `[{manual_id, title, brand, model, page_count}]` |
| `GET /health` | none | `{status, index_points, model_loaded}` |

**Website (`web/`)**, clean and responsive, works on a phone:
- Header with the project name and a one-line explanation.
- Query box with a photo upload button and an optional manual filter dropdown (from `/manuals`).
- Example questions as clickable chips.
- Answer panel: the answer, numeric values highlighted, citation chips (manual and page). Clicking a chip opens that page in the viewer.
- Page viewer showing the cited page image, with zoom.
- Refusal state that explains the manuals do not cover the question.
- Safety notice: confirm values against the manual before acting.
- Footer: latency and cost of the last query, link to the GitHub repository and the results.
- Loading and error states; the backend on a free Space may cold-start, so show "waking up the server" after 5 seconds.
- An "About" page summarising the architecture and the evaluation results table from the README.

---

## 12. Phases

Each phase ends with: tests passing, a commit, `CLAUDE.md` status updated, a learning-log entry, and a short report to the owner.

**Phase 0 — Setup.** STOP: ask (a) equipment category (default home appliances), (b) whether a local GPU is available, (c) the owner's Python, Docker and React experience, (d) the owner to create the GitHub repository `manuallens` and share its URL. Then scaffold the repository (section 8), `pyproject.toml`, `.env.example` (`GEMINI_API_KEY`, `GEMINI_ANSWER_MODEL`, `GEMINI_JUDGE_MODEL`, `QDRANT_URL`, `QDRANT_API_KEY`, `DATA_DIR`, `RENDER_DPI`, `REFUSAL_THRESHOLD`, `ALLOWED_ORIGINS`), `docker-compose.yml` with Qdrant, `.gitignore`, CI skeleton. *Exit:* `uv run pytest` and `ruff` pass; Qdrant dashboard reachable.

**Phase 1 — Data.** STOP: find 20–30 officially published manuals with the owner (suggest manufacturer support pages) and fill `data/manifest.csv`. Implement `download.py` and `render.py` with tests (build tiny PDFs in tests; check 1-based numbering, zero-padded filenames, DPI-correct pixel sizes, text extraction, text-layer detection, JSONL round trip). *Exit:* ≥ 3,000 page images and `pages.jsonl`; report pages per manual and how many lack a text layer.

**Phase 2 — OCR baseline.** Implement `baseline/ocr_rag.py`: text from the text layer or Tesseract, chunking (about 500 tokens, 50 overlap, chunk keeps its page number), dense embeddings, page-level retrieval (best chunk score per page). Write the exercise `notebooks/exercises/retrieval_metrics.py` (Recall@k, nDCG in NumPy) and `eval/metrics.py` with tests. *Exit:* baseline retrieval script returns pages for a query.

**Phase 3 — Gold set and harness.** Draft candidate questions; STOP for the owner to verify and correct the first 50 (all types). Build `eval/run_eval.py` and the report format. Run the OCR baseline on the 50. *Exit:* first committed report with baseline Recall@5.

**Phase 4 — Visual retrieval.** Explain late interaction and MaxSim; write the exercise `maxsim.py` in NumPy. Build `embed.py` (batched, resumable, saves embeddings to disk) and `notebooks/embed_on_colab.ipynb` (STOP: walk the owner through running it on Colab or Kaggle and uploading results to Qdrant). Build `index.py` (multivector collection, `MAX_SIM`, payload: manual_id, page_number, model, has_text_layer) and `retrieve/visual.py`. *Exit:* visual Recall@5 on the same 50 questions; experiment **E1** report.

**Phase 5 — Full gold set.** STOP: complete and verify all 200 text questions and 40 photo queries with the owner. Rerun E1 on the full dev set with per-type breakdown and confidence intervals. *Exit:* E1 final report and the README results table started.

**Phase 6 — Answers and hybrid search.** STOP: ask the owner to create the Gemini API key, add it to `.env`, and set a spending limit. Build `generate/llm.py` (Gemini implementation, JSON output, disk cache, timeout, one retry with backoff, token and cost accounting), `answer.py` (prompt from section 5, citation validation: drop citations not in the retrieved set, refusal), `keyword.py`, `fusion.py`, `router.py`, and the FastAPI app with all endpoints. Write the exercise `bm25_rrf.py`. *Exit:* experiments **E2**, **E7**, **E8** reported; numeric exact match, citation correctness and refusal rates measured; API works locally via `docker compose up`.

**Phase 7 — Photos and website.** Build `photo.py` (describe-then-search) and run experiment **E6** (figure-crop matching only if time allows). Build the Next.js website (section 11) against the local API. *Exit:* photo Recall@5 measured; full demo works locally end to end.

**Phase 8 — Optimisation and observability.** Add per-query logging (FR-11). Run **E4** (quantization; write the exercise `binary_quantization.py`), **E5** (reranking) and **E3** (newer retriever) if time allows. Measure p50/p95 latency and cost per query. *Exit:* reports committed; choose the production configuration with the owner (STOP).

**Phase 9 — Deploy.**
1. Index size check (section 9); STOP if it does not fit Qdrant Cloud free tier.
2. STOP: ask the owner to create a Qdrant Cloud free cluster and share the URL and API key (into `.env` and the Space secrets, never into Git). Upload the production index.
3. STOP: ask the owner to create a Hugging Face account and a Docker Space named `manuallens-api`. Write the Dockerfile and Space README metadata, upload page images to the Space storage (not GitHub), set secrets (`GEMINI_API_KEY`, `QDRANT_URL`, `QDRANT_API_KEY`, `ALLOWED_ORIGINS`), deploy, and test `/health` and `/query`. If p95 latency exceeds 8 s on CPU, report it and propose Modal with a GPU as the alternative.
4. Deploy the website to **Vercel**: install the Vercel CLI (`npm i -g vercel`), STOP for the owner to run `vercel login`, then from `web/` run `vercel link`, set `NEXT_PUBLIC_API_URL` for production with `vercel env add`, and deploy with `vercel --prod`. Connect the GitHub repository so pushes to `main` redeploy automatically. Add the Vercel URL to the backend's `ALLOWED_ORIGINS`.
5. Run the smoke set against the deployed system and record deployed latency and cost.
*Exit:* the public Vercel URL answers questions end to end.

**Phase 10 — Ship.** Finalise CI (ruff, pytest, smoke gate). Write the README: what it does, a screenshot or GIF, architecture diagram (Mermaid), the results table for every experiment with confidence intervals, how to run locally, how to rebuild the index, how to run the evaluation, limitations and failure analysis, licensing note about manuals. Write a 3-minute demo script for the owner to record. Draft resume bullets using only the real measured numbers. Update the GitHub description and topics. *Exit:* every success metric in section 3 is reported in the README, met or not.

If time runs short, cut in this order: FR-13, FR-14, E3, the blog post. Never cut the OCR baseline or the gold test set.

---

## 13. Non-functional requirements

| Area | Requirement |
| --- | --- |
| Latency | Retrieval < 1 s; full answer < 8 s at p95; stream answer text to the UI if the SDK supports it |
| Cost | ≤ USD 0.02 per query; at most 3 page images per LLM call; cache repeated queries |
| Safety | Every numeric value cited; explicit refusals; visible confirm-against-manual notice |
| Reliability | LLM timeouts and one retry; clear error messages when a provider is down |
| Reproducibility | Pinned dependencies (`uv.lock`); one command to rebuild the index; one command to run the evaluation; fixed seeds |
| Observability | One JSON log line per query with pages, scores, prompt hash, tokens, latency, cost |
| Security | Secrets only in `.env` and host secret stores; upload limits; CORS; rate limiting |
| Portability | `docker compose up` starts Qdrant and the API locally |

---

## 14. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Manual copyright | Official sources only; PDFs and pages never in Git; show single pages with a link to the source |
| No local GPU | Embed on Colab or Kaggle as a one-off batch job |
| Query encoder too slow on CPU | Measure; move to Modal with a GPU if p95 > 8 s |
| Index too large for Qdrant free tier | Quantization, pooled prefetch vectors, or a smaller corpus |
| Wrong value trusted | Mandatory citations, page shown, refusal threshold, safety notice |
| Photo queries weak | Report honestly; keep describe-then-search as default |
| Biased gold set | Rephrased questions, held-out test split, owner verifies every item |
| LLM cost overrun | Disk cache, smoke set, spending limit |
| Scope creep | P0 and P1 only until phase 8; follow the cut order |
