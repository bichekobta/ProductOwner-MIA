#!/usr/bin/env python3
"""Run end-to-end performance baseline with all features enabled."""

from __future__ import annotations

import argparse
import json
import os
import time
import urllib.request
from pathlib import Path
from statistics import median
from typing import Dict, List, Tuple


def _optional_env(name: str) -> str:
    return os.getenv(name, "")


def _post_json(url: str, payload: Dict[str, object], timeout: int) -> Dict[str, object]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _clear_metrics_dir(metrics_dir: Path) -> None:
    if metrics_dir.exists():
        for path in metrics_dir.glob("*.jsonl"):
            path.unlink()
    metrics_dir.mkdir(parents=True, exist_ok=True)


def _collect_run_files(metrics_dir: Path) -> List[Path]:
    return sorted(metrics_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime)


def _parse_run_file(path: Path) -> Dict[str, object]:
    node_totals: Dict[str, float] = {}
    node_counts: Dict[str, int] = {}
    run_start = {}
    run_end = {}
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            record = json.loads(line)
            if record.get("type") == "run_start":
                run_start = record
            elif record.get("type") == "run_end":
                run_end = record
            elif record.get("type") == "node_duration":
                node = record.get("node")
                duration = float(record.get("duration_seconds") or 0.0)
                node_totals[node] = node_totals.get(node, 0.0) + duration
                node_counts[node] = node_counts.get(node, 0) + 1
    return {
        "thread_id": path.stem,
        "run_start": run_start,
        "run_end": run_end,
        "node_totals": node_totals,
        "node_counts": node_counts,
    }


def _quantiles(values: List[float]) -> Tuple[float, float, float]:
    if not values:
        return (0.0, 0.0, 0.0)
    values = sorted(values)
    n = len(values)
    def _percentile(p: float) -> float:
        if n == 1:
            return values[0]
        k = (n - 1) * p
        f = int(k)
        c = min(f + 1, n - 1)
        if f == c:
            return values[f]
        return values[f] + (values[c] - values[f]) * (k - f)
    return (_percentile(0.5), _percentile(0.95), _percentile(0.99))


def _format_seconds(value: float) -> str:
    return f"{value:.3f}s"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run performance baseline (all features ON).")
    parser.add_argument("--base-url", default=os.getenv("DEV_AGENT_BASE_URL", "http://localhost:8202"))
    parser.add_argument("--runs", type=int, default=int(os.getenv("BASELINE_RUNS", "5")))
    parser.add_argument("--warmup", type=int, default=int(os.getenv("BASELINE_WARMUP", "1")))
    parser.add_argument("--timeout", type=int, default=int(os.getenv("BASELINE_TIMEOUT", "900")))
    parser.add_argument("--session-id", default=os.getenv("BASELINE_SESSION_ID", "baseline-session"))
    parser.add_argument(
        "--goal",
        default=os.getenv(
            "BASELINE_GOAL",
            "Create a short design note in docs/perf_baseline.md. "
            "Keep scope minimal: no Docker, no runtime validation, no infrastructure changes.",
        ),
    )
    parser.add_argument(
        "--constraints",
        default=os.getenv("BASELINE_CONSTRAINTS", "Performance baseline run"),
        help="Comma-separated constraints",
    )
    parser.add_argument("--metrics-dir", default=os.getenv("RUN_METRICS_DIR", "/tmp/developer-agent-metrics"))
    parser.add_argument(
        "--no-clear",
        action="store_true",
        help="Do not clear existing run metrics before executing.",
    )
    parser.add_argument(
        "--aggregate-only",
        action="store_true",
        help="Skip execution and only aggregate existing run metrics.",
    )
    args = parser.parse_args()

    project_key = _optional_env("ATLASSIAN_PROJECT_KEY")
    space_key = _optional_env("ATLASSIAN_SPACE_KEY")
    minio_bucket = _optional_env("MINIO_BUCKET")

    payload = {
        "session_id": args.session_id,
        "goal": args.goal,
        "constraints": [c.strip() for c in args.constraints.split(",") if c.strip()],
        "qdrant": {},
        "atlassian": {"project_key": project_key, "space_key": space_key},
        "github": {},
        "feature_flags": {
            "jira": True,
            "docs": True,
            "bitbucket": True,
            "github": True,
        },
        "minio_bucket": minio_bucket or None,
        "mcp_provider": os.getenv("MCP_PROVIDER", "codex"),
    }

    metrics_dir = Path(args.metrics_dir)
    if not args.no_clear and not args.aggregate_only:
        _clear_metrics_dir(metrics_dir)

    if not args.aggregate_only:
        total_runs = args.warmup + args.runs
        for idx in range(total_runs):
            start = time.time()
            run_type = "warmup" if idx < args.warmup else "measured"
            print(f"Run {idx + 1}/{total_runs} ({run_type})...")
            _post_json(f"{args.base_url}/v1/run", payload, timeout=args.timeout)
            elapsed = time.time() - start
            print(f"Completed in {elapsed:.1f}s")
            time.sleep(2)

    run_files = _collect_run_files(metrics_dir)
    parsed_runs = [_parse_run_file(path) for path in run_files]
    successful_runs = [
        run for run in parsed_runs if run.get("run_end", {}).get("success") is True
    ]
    if len(successful_runs) < args.runs:
        raise SystemExit(
            f"Expected at least {args.runs} successful runs, found {len(successful_runs)} in {metrics_dir}"
        )
    successful_runs.sort(key=lambda r: r.get("run_end", {}).get("ts", 0))
    parsed_runs = successful_runs[-args.runs :]
    totals = [float(r["run_end"].get("duration_seconds") or 0.0) for r in parsed_runs]

    nodes = ["retriever", "composer", "coder", "validator", "finalizer"]
    node_series: Dict[str, List[float]] = {node: [] for node in nodes}
    for run in parsed_runs:
        node_totals = run["node_totals"]
        for node in nodes:
            node_series[node].append(float(node_totals.get(node, 0.0)))

    p50, p95, p99 = _quantiles(totals)
    lines = []
    lines.append("End-to-End Baseline (all features ON)")
    lines.append(f"- Runs: {args.runs} (warmup {args.warmup})")
    lines.append(f"- P50: {_format_seconds(p50)}")
    lines.append(f"- P95: {_format_seconds(p95)}")
    lines.append(f"- P99: {_format_seconds(p99)}")
    lines.append("")
    lines.append("Per-Node Baseline (sum per run)")
    for node in nodes:
        np50, np95, np99 = _quantiles(node_series[node])
        lines.append(
            f"- {node}: P50 {_format_seconds(np50)} | P95 {_format_seconds(np95)} | P99 {_format_seconds(np99)}"
        )
    lines.append("")
    lines.append("Per-Run Breakdown")
    lines.append("| Run | Total | Retriever | Composer | Coder | Validator | Finalizer | Recovery | Coder Calls |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for idx, run in enumerate(parsed_runs, start=1):
        run_end = run["run_end"]
        totals = run["node_totals"]
        counts = run["node_counts"]
        recovery = run_end.get("recovery_attempts")
        lines.append(
            "| {run} | {total} | {retr} | {comp} | {coder} | {val} | {fin} | {rec} | {coder_calls} |".format(
                run=idx,
                total=_format_seconds(float(run_end.get("duration_seconds") or 0.0)),
                retr=_format_seconds(float(totals.get("retriever", 0.0))),
                comp=_format_seconds(float(totals.get("composer", 0.0))),
                coder=_format_seconds(float(totals.get("coder", 0.0))),
                val=_format_seconds(float(totals.get("validator", 0.0))),
                fin=_format_seconds(float(totals.get("finalizer", 0.0))),
                rec=recovery if recovery is not None else "n/a",
                coder_calls=counts.get("coder", 0),
            )
        )

    report_path = metrics_dir / "baseline_report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote report: {report_path}")


if __name__ == "__main__":
    main()
