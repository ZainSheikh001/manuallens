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

- **Phase:** 0 — Setup. Scaffold, config, tests and CI are done; the Qdrant dashboard check is still open (Docker Desktop installing).
- **Decisions (owner delegated them to Claude, 2026-12-21):**
  - Category: home appliances, focused on washing machines and air conditioners; prefer service/installation manuals.
  - GPU: the local MX550 (2 GB) is too small, so ColQwen indexing runs on Kaggle.
  - Owner experience: not stated; pitch briefs at beginner-to-intermediate level.
  - GitHub repo `manuallens`: public; URL still needed from the owner before the first push.
- **Toolchain (installed via winget):** git 2.56, uv 0.14, Node 26 LTS, Python 3.12.10 (user scope). Set `UV_PYTHON_DOWNLOADS=never` so uv uses that Python. In a new shell, refresh PATH from the registry if the tools aren't found.
- **Checks:** `uv run ruff check .` is clean; `uv run pytest` passes 6/6.
- **Next:** start Qdrant with `docker compose up -d qdrant` and open http://localhost:6333/dashboard, then Phase 1 (pick manuals, then `download.py` and `render.py`).
