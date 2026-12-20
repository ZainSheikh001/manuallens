"""Run the gold set through a retriever and write a report to eval/reports/.

Usage:
  uv run python -m eval.run_eval --system ocr --split dev
  uv run python -m eval.run_eval --system visual --split smoke --name baseline_smoke

Retrieval-level metrics only (Recall@1/5/10, nDCG@10, MRR). Answer-level metrics are
added when the answering pipeline exists (phase 6).
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np

from eval.gold import GoldQuestion, read_gold, select_split
from eval.metrics import bootstrap_ci, ndcg_at_k, recall_at_k, reciprocal_rank
from manuallens.config import get_settings
from manuallens.retrieve.types import PageRetriever, RetrievedPage

REPORTS = Path(__file__).resolve().parent / "reports"
GOLD = Path("data/gold/questions.jsonl")
K_VALUES = (1, 5, 10)
SEED = 0


def git_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        )
        dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True)
        return out.stdout.strip() + ("-dirty" if dirty.stdout.strip() else "")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


SYSTEMS = ("ocr", "bm25", "ocr_hybrid", "visual", "hybrid")


def _ocr(settings: Any) -> tuple[PageRetriever, dict[str, Any]]:
    from manuallens.baseline.ocr_rag import (
        OcrBaselineIndex,
        SentenceTransformerEmbedder,
        index_dir,
    )

    d = index_dir(settings.data_dir)
    meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
    index = OcrBaselineIndex.load(d, SentenceTransformerEmbedder(settings.ocr_embed_model))
    return index, meta


def _bm25(settings: Any) -> tuple[PageRetriever, dict[str, Any]]:
    from manuallens.ingest.render import read_pages_jsonl
    from manuallens.retrieve.bm25 import BM25Index, page_texts

    rows = page_texts(read_pages_jsonl(settings.pages_jsonl), settings.data_dir / "ocr")
    return BM25Index(rows), {"bm25": "rank_bm25.BM25Okapi k1=1.2 b=0.75", "pages": len(rows)}


def load_system(name: str) -> tuple[PageRetriever, dict[str, Any]]:
    """Every system the harness can score; all share the PageRetriever interface."""
    from manuallens.retrieve.fusion import HybridRetriever

    settings = get_settings()
    if name == "ocr":
        index, meta = _ocr(settings)
        return index, {"system": name, **meta}
    if name == "bm25":
        index, meta = _bm25(settings)
        return index, {"system": name, **meta}
    if name == "ocr_hybrid":
        dense, dmeta = _ocr(settings)
        kw, kmeta = _bm25(settings)
        return HybridRetriever(dense, kw), {"system": name, "rrf_k": 60, **dmeta, **kmeta}
    if name in ("visual", "hybrid"):
        from manuallens.retrieve.visual import load_visual_system

        visual, vmeta = load_visual_system("visual", settings)
        if name == "visual":
            return visual, vmeta
        kw, kmeta = _bm25(settings)
        return HybridRetriever(visual, kw), {**vmeta, "system": name, "rrf_k": 60, **kmeta}
    raise ValueError(f"unknown system {name!r}")


def score_question(q: GoldQuestion, ranked: list[RetrievedPage]) -> dict[str, float]:
    keys = [r.key for r in ranked]
    gold = q.gold_keys
    row = {f"recall@{k}": recall_at_k(keys, gold, k) for k in K_VALUES}
    row["ndcg@10"] = ndcg_at_k(keys, gold, 10)
    row["mrr"] = reciprocal_rank(keys, gold)
    return row


def evaluate(
    retriever: PageRetriever, questions: list[GoldQuestion], top_k: int = 10
) -> dict[str, Any]:
    per_question: list[dict[str, Any]] = []
    latencies: list[float] = []
    for q in questions:
        if q.type in ("unanswerable", "photo"):
            continue  # unanswerable: refusal metrics (phase 6); photo: needs photo.py (phase 7)
        t0 = time.perf_counter()
        ranked = retriever.search(q.question, top_k=top_k)
        latencies.append(time.perf_counter() - t0)
        per_question.append(
            {
                "id": q.id,
                "type": q.type,
                "verified": q.verified,
                "question": q.question,
                "gold": sorted(q.gold_keys),
                "retrieved": [[r.manual_id, r.page_number, round(r.score, 4)] for r in ranked],
                **score_question(q, ranked),
            }
        )
    metric_names = [f"recall@{k}" for k in K_VALUES] + ["ndcg@10", "mrr"]
    overall = (
        {m: bootstrap_ci([r[m] for r in per_question], seed=SEED) for m in metric_names}
        if per_question
        else {}
    )
    by_type: dict[str, dict[str, Any]] = {}
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in per_question:
        groups[r["type"]].append(r)
    for t, rows in sorted(groups.items()):
        by_type[t] = {"n": len(rows)} | {
            m: bootstrap_ci([r[m] for r in rows], seed=SEED) for m in ("recall@5", "ndcg@10")
        }
    return {
        "n_scored": len(per_question),
        "n_unverified": sum(not r["verified"] for r in per_question),
        "overall": overall,
        "by_type": by_type,
        "latency_s": {
            "p50": float(np.percentile(latencies, 50)) if latencies else None,
            "p95": float(np.percentile(latencies, 95)) if latencies else None,
        },
        "per_question": per_question,
    }


def _fmt(ci: tuple[float, float, float]) -> str:
    est, lo, hi = ci
    return f"{est:.3f} [{lo:.3f}, {hi:.3f}]"


def to_markdown(report: dict[str, Any]) -> str:
    cfg, res = report["config"], report["results"]
    lines = [
        f"# Retrieval evaluation: `{cfg['system']}` on `{cfg['split']}`",
        "",
        f"- Date: {report['created']}  \n- Commit: `{report['git_commit']}`",
        f"- Questions scored: {res['n_scored']} (unverified: {res['n_unverified']})",
        f"- 95% CIs: percentile bootstrap, 1,000 resamples, seed {SEED}",
        "",
    ]
    if res["n_unverified"]:
        lines += [
            "> **Provisional:** some gold questions are not yet verified by the owner.",
            "",
        ]
    lines += ["## Overall", "", "| Metric | Value [95% CI] |", "| --- | --- |"]
    lines += [f"| {m} | {_fmt(ci)} |" for m, ci in res["overall"].items()]
    lines += [
        "",
        "## By question type",
        "",
        "| Type | n | Recall@5 | nDCG@10 |",
        "| --- | --- | --- | --- |",
    ]
    for t, row in res["by_type"].items():
        lines.append(f"| {t} | {row['n']} | {_fmt(row['recall@5'])} | {_fmt(row['ndcg@10'])} |")
    lat = res["latency_s"]
    if lat["p50"] is not None:
        lines += [
            "",
            f"Retrieval latency: p50 {lat['p50'] * 1000:.0f} ms, p95 {lat['p95'] * 1000:.0f} ms",
        ]
    misses = [r for r in res["per_question"] if r["recall@5"] == 0.0][:20]
    lines += ["", f"## Misses at Recall@5 (first {len(misses)})", ""]
    lines += ["| id | type | gold | top 3 retrieved | label |", "| --- | --- | --- | --- | --- |"]
    for r in misses:
        gold = ", ".join(f"{m} p{p}" for m, p in r["gold"])
        top = ", ".join(f"{m} p{p}" for m, p, _ in r["retrieved"][:3])
        lines.append(f"| {r['id']} | {r['type']} | {gold} | {top} | _to label_ |")
    lines += ["", "## Configuration", "", "```json", json.dumps(cfg, indent=2), "```", ""]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--system", choices=SYSTEMS, required=True)
    parser.add_argument("--split", choices=["smoke", "dev", "test", "all"], default="dev")
    parser.add_argument("--gold", type=Path, default=GOLD)
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--name", help="report file stem (default: date_system_split)")
    args = parser.parse_args()

    questions = select_split(read_gold(args.gold), args.split)
    retriever, sys_cfg = load_system(args.system)
    results = evaluate(retriever, questions, top_k=args.top_k)
    now = dt.datetime.now().astimezone()
    report = {
        "created": now.isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "config": {"split": args.split, "top_k": args.top_k, "gold": str(args.gold), **sys_cfg},
        "results": results,
    }
    stem = args.name or f"{now:%Y%m%d-%H%M}_{args.system}_{args.split}"
    REPORTS.mkdir(parents=True, exist_ok=True)
    (REPORTS / f"{stem}.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (REPORTS / f"{stem}.md").write_text(to_markdown(report), encoding="utf-8")
    print(to_markdown(report).split("## Misses")[0])
    print(f"Report: eval/reports/{stem}.md")


if __name__ == "__main__":
    main()
