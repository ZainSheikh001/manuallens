# Learning log

One entry per phase: what was built, the concepts behind it, the measured result, and one interview question.

## Phase 0 — Setup (2026-12-21)

**Built.** Repository skeleton (PRD section 8), `pyproject.toml` with a `uv.lock`, typed settings in `src/manuallens/config.py`, `.env.example`, a Qdrant `docker-compose.yml`, `.gitignore` that keeps manuals and page images out of Git, and a GitHub Actions CI workflow (ruff lint + format check + pytest).

**Concepts.**
- *Lockfiles*: `uv.lock` pins every transitive dependency so an evaluation number can be reproduced months later; `uv sync --locked` in CI fails if the lock is stale.
- *Twelve-factor config*: everything that varies between laptop, CI and the deployed Space (keys, URLs, thresholds) comes from the environment, so the same image runs everywhere. `SecretStr` stops keys leaking into logs and reprs.
- *Data hygiene*: manuals are copyrighted, so only the manifest (pointers to official URLs) is versioned; the pipeline must be able to rebuild everything from it.

**Measured.** Qdrant v1.20.4 runs under Docker Compose; `/collections` answers and the dashboard returns HTTP 200. `ruff check` clean; 6/6 tests pass (defaults, env parsing, `.env` loading, empty-string handling, DPI validation, `.env.example` loads cleanly).

**Interview question.** *Why read the refusal threshold and model names from environment variables rather than hard-coding them?* Because they are experiment knobs (E7, E8): changing them must not require a code change, and the evaluation report records the config that produced each number.
