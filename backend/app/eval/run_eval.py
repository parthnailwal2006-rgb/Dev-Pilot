"""Baseline RAG retrieval & agent plan-flag evaluator (Phase 12).

Reports proper IR metrics separately rather than conflating Hit Rate with Recall:
  - Hit Rate@K: fraction of cases with >= 1 relevant document in top-K.
  - Recall@K:   mean |Relevant ∩ Retrieved@K| / |Relevant|.
  - Precision@K: mean |Relevant ∩ Retrieved@K| / |Retrieved@K|.
  - MRR@K:      mean reciprocal rank (1/rank) of first relevant document.
  - Plan Flag Accuracy (include_docs): exact boolean match on ``include_docs``.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import sys
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.agents.manager import plan_task_node
from app.core.tracing import (
    configure_langsmith_tracing,
    redact_text,
    traceable_redacted,
)
from app.db.pool import close_pool, init_pool
from app.rag.retriever import hybrid_search

DEFAULT_DATASET_PATH = Path(__file__).parent / "dataset.json"
DEFAULT_TOP_K = 5
_REQUIRED_CASE_KEYS = frozenset({"id", "query", "expected_files", "expect_docs"})


def _normalize_path(path: str) -> str:
    return path.strip().replace("\\", "/").lstrip("./").lower()


def validate_dataset(raw: Any) -> list[dict[str, Any]]:
    """Validate evaluation dataset schema and reject duplicate or malformed cases."""
    if not isinstance(raw, list) or not raw:
        raise ValueError("Evaluation dataset must be a non-empty JSON list.")

    seen_ids: set[str] = set()
    validated: list[dict[str, Any]] = []
    for idx, case in enumerate(raw):
        if not isinstance(case, dict):
            raise TypeError(f"Dataset case at index {idx} must be an object.")
        missing = _REQUIRED_CASE_KEYS - set(case.keys())
        if missing:
            raise ValueError(f"Dataset case {idx} missing required keys: {sorted(missing)}")

        case_id = case["id"]
        if not isinstance(case_id, str) or not case_id.strip():
            raise ValueError(f"Dataset case {idx} must have a non-empty string 'id'.")
        if case_id in seen_ids:
            raise ValueError(f"Duplicate dataset case id: '{case_id}'.")
        seen_ids.add(case_id)

        query = case["query"]
        if not isinstance(query, str) or not query.strip():
            raise ValueError(f"Dataset case '{case_id}' must have a non-empty string 'query'.")

        expected_files = case["expected_files"]
        if (
            not isinstance(expected_files, list)
            or not expected_files
            or not all(isinstance(p, str) and p.strip() for p in expected_files)
        ):
            raise ValueError(
                f"Dataset case '{case_id}' must have a non-empty list of file paths in 'expected_files'."
            )

        if not isinstance(case["expect_docs"], bool):
            raise TypeError(f"Dataset case '{case_id}' must have a boolean 'expect_docs'.")

        expected_citations = case.get("expected_citations", [])
        if not isinstance(expected_citations, list) or not all(
            isinstance(c, str) for c in expected_citations
        ):
            raise ValueError(
                f"Dataset case '{case_id}' 'expected_citations' must be a list of strings."
            )

        validated.append(case)
    return validated


def compute_retrieval_metrics(
    retrieved_paths: list[str],
    expected_files: list[str],
    top_k: int = DEFAULT_TOP_K,
) -> dict[str, float]:
    """Compute Hit@K, Recall@K, Precision@K, and reciprocal rank for one case."""
    if top_k < 1:
        raise ValueError("top_k must be >= 1")
    norm_expected = {_normalize_path(p) for p in expected_files}
    norm_retrieved: list[str] = []
    seen: set[str] = set()
    for raw_path in retrieved_paths:
        norm = _normalize_path(raw_path)
        if norm not in seen:
            seen.add(norm)
            norm_retrieved.append(norm)
        if len(norm_retrieved) >= top_k:
            break

    hits = sum(1 for p in norm_retrieved if p in norm_expected)
    hit_at_k = 1.0 if hits > 0 else 0.0
    recall_at_k = hits / len(norm_expected) if norm_expected else 0.0
    precision_at_k = hits / len(norm_retrieved) if norm_retrieved else 0.0

    rr = 0.0
    for rank, path in enumerate(norm_retrieved, start=1):
        if path in norm_expected:
            rr = 1.0 / rank
            break

    return {
        "hit_at_k": hit_at_k,
        "recall_at_k": recall_at_k,
        "precision_at_k": precision_at_k,
        "reciprocal_rank": rr,
    }


def compare_with_baseline(
    current_summary: dict[str, float],
    baseline_summary: dict[str, float],
) -> dict[str, float]:
    """Compute metric deltas (current - baseline) for regression detection."""
    deltas: dict[str, float] = {}
    for key, current_val in current_summary.items():
        base_val = baseline_summary.get(key)
        if isinstance(base_val, (int, float)) and isinstance(current_val, (int, float)):
            deltas[key] = round(float(current_val) - float(base_val), 4)
    return deltas


@traceable_redacted(name="devpilot_eval_hybrid_search", run_type="retriever")
async def _traced_hybrid_search(repo_id: str, query: str, top_k: int) -> list[dict[str, Any]]:
    return await hybrid_search(repo_id=repo_id, query=query, top_k=top_k)


async def evaluate(
    repo_id: str,
    *,
    dataset_path: Path = DEFAULT_DATASET_PATH,
    top_k: int = DEFAULT_TOP_K,
    output_path: Path | None = None,
    baseline_path: Path | None = None,
) -> dict[str, Any]:
    """Run deterministic evaluation metrics over the dataset with isolated error handling."""
    raw_bytes = dataset_path.read_bytes()
    dataset_sha256 = hashlib.sha256(raw_bytes).hexdigest()[:16]
    dataset = validate_dataset(json.loads(raw_bytes.decode("utf-8")))
    tracing_enabled = configure_langsmith_tracing()

    run_id = str(uuid.uuid4())
    started_at = datetime.now(UTC).isoformat()
    case_results: list[dict[str, Any]] = []
    models_seen: set[str] = set()

    try:
        await init_pool()
        for case in dataset:
            t0 = time.perf_counter()
            record: dict[str, Any] = {
                "id": case["id"],
                "category": case.get("category", "general"),
                "expect_docs": case["expect_docs"],
                "expected_files": case["expected_files"],
                "status": "ok",
                "error": None,
                "latency_ms": 0.0,
                "retrieved_files": [],
                "metrics": {
                    "hit_at_k": 0.0,
                    "recall_at_k": 0.0,
                    "precision_at_k": 0.0,
                    "reciprocal_rank": 0.0,
                },
                "predicted_include_docs": None,
                "plan_flag_match": False,
                "gateway_meta": None,
            }
            try:
                chunks = await _traced_hybrid_search(
                    repo_id=repo_id,
                    query=case["query"],
                    top_k=top_k,
                )
                retrieved_paths = [
                    str(c["file_path"])
                    for c in chunks
                    if isinstance(c, dict) and isinstance(c.get("file_path"), str)
                ]
                record["retrieved_files"] = retrieved_paths
                record["metrics"] = compute_retrieval_metrics(
                    retrieved_paths=retrieved_paths,
                    expected_files=case["expected_files"],
                    top_k=top_k,
                )

                # plan_task_node computes `bool(state.get("include_docs") or plan.needs_docs)`,
                # so passing include_docs=False tests whether the planner infers docs work.
                plan = await plan_task_node({"user_request": case["query"], "include_docs": False})
                predicted_docs = bool(plan.get("include_docs", False))
                record["predicted_include_docs"] = predicted_docs
                record["plan_flag_match"] = predicted_docs == case["expect_docs"]
                gw_meta = plan.get("gateway_meta")
                if isinstance(gw_meta, dict):
                    record["gateway_meta"] = gw_meta
                    prov = gw_meta.get("provider", "unknown")
                    model = gw_meta.get("model", "unknown")
                    models_seen.add(f"{prov}:{model}")
            except Exception as exc:  # noqa: BLE001 - isolate per-case failures
                record["status"] = "error"
                record["error"] = redact_text(f"{type(exc).__name__}: {exc}")
            finally:
                record["latency_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
            case_results.append(record)
    finally:
        await close_pool()

    total = len(case_results)
    succeeded = [r for r in case_results if r["status"] == "ok"]
    denom = len(succeeded) or 1
    summary = {
        "hit_rate_at_k": round(sum(r["metrics"]["hit_at_k"] for r in succeeded) / denom, 4),
        "recall_at_k": round(sum(r["metrics"]["recall_at_k"] for r in succeeded) / denom, 4),
        "precision_at_k": round(sum(r["metrics"]["precision_at_k"] for r in succeeded) / denom, 4),
        "mrr_at_k": round(sum(r["metrics"]["reciprocal_rank"] for r in succeeded) / denom, 4),
        "plan_flag_accuracy": round(
            sum(1.0 for r in succeeded if r["plan_flag_match"]) / denom, 4
        ),
        "error_rate": round((total - len(succeeded)) / total, 4) if total else 0.0,
    }

    report: dict[str, Any] = {
        "run_id": run_id,
        "started_at": started_at,
        "repo_id": repo_id,
        "dataset_path": str(dataset_path),
        "dataset_sha256": dataset_sha256,
        "top_k": top_k,
        "tracing_enabled": tracing_enabled,
        "models_seen": sorted(models_seen),
        "total_cases": total,
        "succeeded_cases": len(succeeded),
        "summary": summary,
        "cases": case_results,
    }

    if baseline_path is not None and baseline_path.is_file():
        baseline_payload = json.loads(baseline_path.read_text(encoding="utf-8"))
        base_summary = baseline_payload.get("summary")
        if isinstance(base_summary, dict):
            report["baseline_deltas"] = compare_with_baseline(summary, base_summary)

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report


def _print_summary(report: dict[str, Any]) -> None:
    k = report["top_k"]
    s = report["summary"]
    print(
        f"Run {report['run_id']} | Dataset {report['dataset_sha256']} "
        f"| Cases {report['succeeded_cases']}/{report['total_cases']} "
        f"| Tracing={'on' if report['tracing_enabled'] else 'off'}"
    )
    print(
        f"Hit Rate@{k}: {s['hit_rate_at_k']:.2%} | Recall@{k}: {s['recall_at_k']:.2%} "
        f"| Precision@{k}: {s['precision_at_k']:.2%} | MRR@{k}: {s['mrr_at_k']:.4f} "
        f"| Plan Flag Accuracy (include_docs): {s['plan_flag_accuracy']:.2%}"
    )
    if "baseline_deltas" in report:
        print(f"Baseline Deltas: {json.dumps(report['baseline_deltas'])}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DevPilot RAG & Plan-Flag Baseline Evaluator")
    parser.add_argument("repo_id", help="Indexed repository UUID")
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K)
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--baseline", type=Path, default=None)
    args = parser.parse_args(argv)

    coro = evaluate(
        args.repo_id,
        dataset_path=args.dataset,
        top_k=args.top_k,
        output_path=args.output,
        baseline_path=args.baseline,
    )
    # psycopg 3 async requires SelectorEventLoop on Windows.
    if sys.platform == "win32":
        report = asyncio.run(coro, loop_factory=asyncio.SelectorEventLoop)
    else:
        report = asyncio.run(coro)
    _print_summary(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
