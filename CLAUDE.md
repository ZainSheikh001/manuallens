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

- **Phase:** 0 — Setup (not started; waiting on owner answers).
- **Done:** `docs/PRD.md`, `CLAUDE.md`, `docs/learning-log.md` written.
- **Environment found (2026-12-21):** none of git, Python, uv, Docker, Node are on PATH on this Windows machine. They must be installed before scaffolding can be verified. winget is available. GPU: NVIDIA GeForce MX550, 2 GB VRAM (below the 8 GB bar, so indexing runs on Colab/Kaggle).
- **Not yet committed:** git is missing, so the first commit waits until it is installed.
- **Waiting on owner:** (a) equipment category, (b) local GPU?, (c) Python/Docker/React experience, (d) GitHub repo URL, plus tool installation.
- **Next:** scaffold repository per PRD section 8 once answers arrive.
