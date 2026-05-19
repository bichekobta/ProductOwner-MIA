"""Run-level metrics capture for reproducible performance baselines."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, Optional


def _metrics_dir() -> Path:
    base = os.getenv("RUN_METRICS_DIR", "/tmp/developer-agent-metrics")
    path = Path(base)
    path.mkdir(parents=True, exist_ok=True)
    return path


def _run_file(thread_id: str) -> Path:
    safe_id = thread_id.replace("/", "_")
    return _metrics_dir() / f"{safe_id}.jsonl"


def _append_record(thread_id: str, record: Dict[str, Any]) -> None:
    record["thread_id"] = thread_id
    record["ts"] = time.time()
    path = _run_file(thread_id)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")


def record_run_start(
    thread_id: str,
    payload: Dict[str, Any],
) -> None:
    """Record run start metadata for baseline reconstruction."""
    record = {
        "type": "run_start",
        "session_id": payload.get("session_id"),
        "goal_length": len(payload.get("goal", "")),
        "constraints_count": len(payload.get("constraints", []) or []),
        "feature_flags": payload.get("feature_flags", {}),
        "mcp_provider": payload.get("mcp_provider"),
        "project_id": payload.get("project_id"),
        "project_name": payload.get("project_name"),
        "minio_bucket": payload.get("minio_bucket"),
        "atlassian_config": payload.get("atlassian", {}),
        "github_config": payload.get("github", {}),
        "qdrant_config": payload.get("qdrant", {}),
    }
    _append_record(thread_id, record)


def record_run_end(
    thread_id: str,
    duration_seconds: float,
    success: bool,
    summary: Optional[str],
    result: Dict[str, Any],
) -> None:
    """Record run completion stats."""
    record = {
        "type": "run_end",
        "duration_seconds": duration_seconds,
        "success": success,
        "summary": (summary or "")[:200],
        "recovery_attempts": result.get("recovery_attempts"),
        "plan_items": len(result.get("plan_items") or []),
        "completed_items": len(result.get("completed_items") or []),
        "needs_recovery": result.get("needs_recovery"),
    }
    _append_record(thread_id, record)


def record_node_duration(
    thread_id: Optional[str],
    node: str,
    duration_seconds: float,
    success: bool,
) -> None:
    """Record per-node execution duration for a run."""
    if not thread_id:
        return
    record = {
        "type": "node_duration",
        "node": node,
        "duration_seconds": duration_seconds,
        "success": success,
    }
    _append_record(thread_id, record)
