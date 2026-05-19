"""Coder node for developer agent.

Executes plan items iteratively using MCP providers.
"""

from __future__ import annotations

import logging
import math
import os
import time
from typing import Any, Dict, List

from app.services.graph.graph_state import AgentState
from app.services.graph.graph_utils import _emit
from app.observability.metrics import observe_external_call, observe_node_duration
from app.observability.run_metrics import record_node_duration
from app.prompts.coder_prompt import (
    build_coder_prompt,
    build_codex_base_instructions,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def coder(state: AgentState) -> Dict[str, Any]:
    """
    ITERATIVE coder node: executes ONE item from the plan at a time.

    CHANGE (FASE 7 - ITERATIVE): Now executes individual items from plan_items.
    - Reads current_item_index to know which item to execute
    - Generates code ONLY for that specific item
    - Updates current_item_index and completed_items when done
    - Returns to router which decides: continue to next item OR go to validator

    CHANGE (COMPOSER INTEGRATION): Uses plan_items structured by composer.
    CHANGE (MCP Provider): Uses Codex MCP for code generation.
    """
    import os

    from app.services.adapters.mcp_adapters import call_codex_via_mcp

    from pathlib import Path
    import subprocess

    start_time = time.perf_counter()
    logs = state.get("logs", {}).copy()
    artifacts = state.get("artifacts", {}).copy()

    def _resolve_phase_size(total_items: int) -> int:
        """Determine phase size (items per Codex invocation).

        Larger phase size = fewer Codex calls = less latency
        But too large = risk of incomplete implementation

        Strategy:
        - Small projects (<=5 items): 4-5 items per phase (1-2 Codex calls)
        - Medium projects (6-10 items): 3-4 items per phase
        - Large projects (>10 items): ~3 items per phase
        """
        configured = os.getenv("CODER_PHASE_SIZE")
        if configured:
            try:
                size = int(configured)
                return max(1, size)
            except ValueError:
                logger.warning(
                    "[Coder] Invalid CODER_PHASE_SIZE=%s, falling back to auto",
                    configured,
                )

        # Optimized defaults to reduce Codex invocations
        if total_items <= 5:
            return min(4, total_items)  # Small projects: 4 items per phase
        elif total_items <= 10:
            return 4  # Medium projects: 4 items per phase
        else:
            return max(3, math.ceil(total_items / 4))  # Large: ~4 phases total

    def _combine_phase_items(items: List[Dict[str, Any]]) -> Dict[str, Any]:
        item_numbers = [str(item.get("item_number", "")) for item in items]
        start_label = item_numbers[0] if item_numbers else "?"
        end_label = item_numbers[-1] if item_numbers else start_label
        titles = [item.get("title", "") for item in items if item.get("title")]
        goals = [item.get("goal", "") for item in items if item.get("goal")]
        combined_files: List[Dict[str, Any]] = []
        for item in items:
            for file_info in item.get("files", []) or []:
                merged = dict(file_info)
                if merged.get("purpose"):
                    merged["purpose"] = (
                        f"{merged['purpose']} (item {item.get('item_number')})"
                    )
                else:
                    merged["purpose"] = f"From item {item.get('item_number')}"
                combined_files.append(merged)
        combined_goal = "\n".join(f"- {goal}" for goal in goals) if goals else ""
        combined_title = (
            f"Phase Items {start_label}-{end_label}: "
            f"{'; '.join(titles[:3])}{'...' if len(titles) > 3 else ''}"
        )
        return {
            "item_number": f"{start_label}-{end_label}",
            "title": combined_title,
            "goal": combined_goal,
            "files": combined_files,
            "dependencies": "ALL previous items",
            "validation": "All files for this phase are created/updated correctly",
            "status": "pending",
            "phase_items": items,
        }

    def _normalize_path(path: str) -> str:
        return path.replace("\\", "/").lstrip("./")

    def _git_list_files(root: str) -> List[str]:
        if not os.path.isdir(os.path.join(root, ".git")):
            return []
        try:
            result = subprocess.run(
                ["git", "-C", root, "ls-files"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                return [line.strip() for line in result.stdout.splitlines() if line.strip()]
        except Exception:
            pass
        return []

    def _scan_workspace_files(root: str) -> List[str]:
        existing: List[str] = []
        try:
            workspace_path = Path(root)
            if workspace_path.exists():
                for dirpath, dirs, files in os.walk(root):
                    dirs[:] = [
                        d
                        for d in dirs
                        if d
                        not in {
                            ".artifacts",
                            ".git",
                            ".mcp",
                            "node_modules",
                            "__pycache__",
                            "venv",
                            ".venv",
                            "dist",
                            "build",
                            "target",
                        }
                    ]
                    for file in files:
                        file_path = Path(dirpath) / file
                        try:
                            relative_path = file_path.relative_to(root)
                            existing.append(str(relative_path))
                        except ValueError:
                            continue
        except Exception as scan_exc:
            logger.warning(
                "[Coder] Failed to scan workspace | error=%s",
                scan_exc,
                exc_info=True,
            )
        return existing

    def _git_changed_files(root: str) -> List[str]:
        if not os.path.isdir(os.path.join(root, ".git")):
            return []
        try:
            result = subprocess.run(
                ["git", "-C", root, "status", "--porcelain"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode != 0:
                return []
            changed = []
            for line in result.stdout.splitlines():
                entry = line[3:].strip()
                if not entry:
                    continue
                if "->" in entry:
                    entry = entry.split("->")[-1].strip()
                changed.append(entry)
            return changed
        except Exception:
            return []

    def _diff_patch_has_content(path: str) -> bool:
        try:
            if path and os.path.exists(path):
                return os.path.getsize(path) > 0
        except Exception:
            return False
        return False

    def _snapshot_workspace(root: str) -> Dict[str, Dict[str, float]]:
        snapshot = {}
        try:
            workspace_path = Path(root)
            if workspace_path.exists():
                for dirpath, dirs, files in os.walk(root):
                    dirs[:] = [
                        d
                        for d in dirs
                        if d
                        not in {
                            ".artifacts",
                            ".git",
                            ".mcp",
                            "node_modules",
                            "__pycache__",
                            "venv",
                            ".venv",
                            "dist",
                            "build",
                            "target",
                        }
                    ]
                    for file in files:
                        file_path = Path(dirpath) / file
                        try:
                            rel_path = _normalize_path(str(file_path.relative_to(root)))
                            stat = file_path.stat()
                            snapshot[rel_path] = {
                                "mtime": stat.st_mtime,
                                "size": stat.st_size,
                            }
                        except Exception:
                            continue
        except Exception:
            return {}
        return snapshot

    def _diff_snapshots(
        before: Dict[str, Dict[str, float]],
        after: Dict[str, Dict[str, float]],
    ) -> List[str]:
        changed = []
        for path, meta in after.items():
            prev = before.get(path)
            if not prev:
                changed.append(path)
                continue
            if meta.get("mtime") != prev.get("mtime") or meta.get("size") != prev.get("size"):
                changed.append(path)
        return changed

    plan_items = state.get("plan_items", [])
    current_item_index = state.get("current_item_index", 0)
    completed_items = state.get("completed_items", []).copy()
    item_retry_counts = state.get("item_retry_counts", {}).copy()
    abort_coding = False
    phase_items: List[Dict[str, Any]] = []

    if not plan_items:
        logger.warning(
            "[Coder] No plan_items found | thread=%s | falling back to complete implementation",
            state.get("thread_id"),
        )
        current_item = {
            "item_number": 1,
            "title": "Complete Project Implementation",
            "goal": state.get("goal", ""),
            "files": [],
            "dependencies": "None",
            "validation": "All code generated successfully"
        }
        phase_items = [current_item]
    elif current_item_index >= len(plan_items):
        logger.error(
            "[Coder] current_item_index out of bounds | index=%s | total_items=%s",
            current_item_index,
            len(plan_items),
        )
        return {
            "logs": logs,
            "artifacts": artifacts,
            "current_item_index": current_item_index,
            "completed_items": completed_items,
        }
    else:
        phase_size = _resolve_phase_size(len(plan_items))
        if plan_items[current_item_index].get("is_recovery"):
            phase_size = 1
        phase_items = plan_items[current_item_index: current_item_index + phase_size]
        if len(phase_items) > 1:
            current_item = _combine_phase_items(phase_items)
        else:
            current_item = phase_items[0]

    phase_span = str(current_item_index + 1)
    if len(phase_items) > 1:
        phase_span = f"{current_item_index + 1}-{current_item_index + len(phase_items)}"

    logger.info(
        "[Coder] Executing item %s/%s | title='%s' | thread=%s",
        phase_span,
        len(plan_items),
        current_item.get("title", "Unknown"),
        state.get("thread_id"),
    )

    _emit(
        "developer.coder_item_started",
        {
            "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
            "item_number": current_item.get("item_number"),
            "item_title": current_item.get("title"),
            "item_index": current_item_index,
            "phase_span": phase_span,
            "phase_item_count": len(phase_items),
            "total_items": len(plan_items),
            "mcp_provider": state.get("mcp_provider", "codex"),
        },
    )

    architecture_details = state.get("architecture_details", {})
    recommended_stack = architecture_details.get("recommended_stack", [])
    development_plan = state.get("development_plan", "")

    if not development_plan:
        raise RuntimeError("Composer did not provide development_plan")
    else:
        logger.info(
            "[Coder] Using composer's development plan | length=%s chars",
            len(development_plan),
        )
        logs["coder_plan_source"] = (
            f"Using composer plan ({len(development_plan)} chars)"
        )

    acceptance_criteria = state.get("acceptance_criteria", [])
    technical_specifications = state.get("technical_specifications", {})

    mcp_provider = state.get("mcp_provider", "codex").lower()
    if mcp_provider != "codex":
        logger.info(
            "[Coder] Forcing mcp_provider=codex (requested=%s)",
            mcp_provider,
        )
        mcp_provider = "codex"

    existing_files = artifacts.get("existing_files_cache", []).copy()

    base_workspace_dir = os.getenv("WORKSPACE_DIR")
    if not base_workspace_dir:
        raise RuntimeError("WORKSPACE_DIR must be set")

    project_id = state.get("project_id")
    if project_id:
        cwd = os.path.join(base_workspace_dir, project_id)
        from pathlib import Path
        Path(cwd).mkdir(parents=True, exist_ok=True)
    else:
        cwd = base_workspace_dir

    # Save full development plan to file for Codex to reference (reduces prompt tokens)
    if development_plan and current_item_index == 0:
        try:
            plan_file = Path(cwd) / "DEVELOPMENT_PLAN.md"
            plan_file.write_text(development_plan, encoding="utf-8")
            logger.info("[Coder] Saved development plan to %s", plan_file)
        except Exception as plan_exc:
            logger.warning("[Coder] Could not save plan file: %s", plan_exc)

    if current_item_index > 0 and not existing_files:
        existing_files = _git_list_files(cwd)
        if not existing_files:
            existing_files = _scan_workspace_files(cwd)
        if existing_files:
            artifacts["existing_files_cache"] = existing_files
            logger.info(
                "[Coder] Loaded existing files cache | item=%s/%s | existing_files=%s",
                phase_span,
                len(plan_items),
                len(existing_files),
            )


    mcp_name = "Codex MCP"

    prompt = build_coder_prompt(
        mcp_name=mcp_name,
        current_item=current_item,
        current_item_index=current_item_index,
        plan_items=plan_items,
        completed_items=completed_items,
        existing_files=existing_files,
        development_plan=development_plan,
        acceptance_criteria=acceptance_criteria,
        technical_specifications=technical_specifications,
        cwd=cwd,
    )


    result = None
    actual_provider = mcp_provider
    success = False
    events_path = None
    
    pre_snapshot = {}
    if not os.path.isdir(os.path.join(cwd, ".git")):
        pre_snapshot = _snapshot_workspace(cwd)

    if mcp_provider == "codex":
        try:
            approval_policy = os.getenv("CODEX_APPROVAL_POLICY", "never")
            sandbox = os.getenv("CODEX_SANDBOX", "danger-full-access")
            if not approval_policy or not sandbox:
                raise RuntimeError("CODEX_APPROVAL_POLICY and CODEX_SANDBOX must be set")
            model = os.getenv("CODEX_MODEL")

            _emit(
                "developer.coder_started",
                {
                    "thread_id": state.get("thread_id"),
                    "session_id": state.get("session_id"),
                    "mcp_provider": "codex",
                    "model": model,
                    "cwd": cwd,
                    "plan_preview": development_plan[:200]
                    if development_plan
                    else "No plan",
                },
            )

            logger.info(
                "[DeveloperGraph] Calling Codex MCP | cwd=%s | model=%s | prompt_length=%d",
                cwd,
                model,
                len(prompt),
            )

            base_instructions = build_codex_base_instructions(recommended_stack)

            try:
                logger.info("[DeveloperGraph] Entering call_codex_via_mcp...")
                codex_start = time.perf_counter()
                result = call_codex_via_mcp(
                    prompt=prompt,
                    cwd=cwd,
                    approval_policy=approval_policy,
                    sandbox=sandbox,
                    model=model,
                    base_instructions=base_instructions,
                )
                observe_external_call(
                    service="codex",
                    operation="exec",
                    duration=time.perf_counter() - codex_start,
                    success=bool(result.get("success", False)),
                )
                logger.info("[DeveloperGraph] call_codex_via_mcp returned successfully")
            except Exception as codex_call_exc:
                logger.error(
                    f"[DeveloperGraph] call_codex_via_mcp raised exception: {codex_call_exc}",
                    exc_info=True
                )
                observe_external_call(
                    service="codex",
                    operation="exec",
                    duration=time.perf_counter() - codex_start,
                    success=False,
                )
                raise

            logger.info(
                "[DeveloperGraph] Codex MCP returned | success=%s | events_path=%s | "
                "commands=%d | errors=%d",
                result.get("success"),
                result.get("events_path"),
                len(result.get("commands", [])),
                len(result.get("errors", [])),
            )

            actual_provider = "codex"
            success = bool(result.get("success", False))
            events_path = result.get("events_path")

            if success:
                logger.info(
                    " Codex execution successful | session=%s",
                    state.get("thread_id"),
                )
            else:
                logger.warning(
                    " Codex execution completed with warnings | session=%s | errors=%s",
                    state.get("thread_id"),
                    result.get("errors", []),
                )
        except RuntimeError as codex_exc:
            duration = time.perf_counter() - start_time
            observe_node_duration(
                node="coder",
                duration=duration,
                success=False,
            )
            record_node_duration(state.get("thread_id"), "coder", duration, False)
            logger.error(
                "Codex execution failed | session=%s | error=%s",
                state.get("thread_id"),
                codex_exc,
            )
            raise

    if result:
        summary = (
            result.get("summary") or f"{actual_provider.capitalize()} run completed"
        )
        logs["coder"] = summary
        commands = result.get("commands") or []
        if commands:
            logs["coder_commands"] = "; ".join(" ".join(cmd) for cmd in commands)
        if events_path:
            artifacts[f"{actual_provider}_events"] = events_path
        for idx, cmd in enumerate(commands):
            _emit(
                "developer.coder_command",
                {"thread_id": state.get("thread_id"), "session_id": state.get("session_id"), "index": idx, "command": cmd},
            )
    else:
        summary = f"{actual_provider.capitalize()} run failed: No result"
        logs["coder"] = summary
        success = False
    artifacts.setdefault("diff_patch", "/workspace/.artifacts/diff.patch")
    if result and result.get("diff_patch"):
        artifacts["diff_patch"] = result.get("diff_patch")

    files_changed = []
    if result:
        files_changed = result.get("files_changed") or []
    if not files_changed:
        files_changed = _git_changed_files(cwd)
    if not files_changed and pre_snapshot:
        post_snapshot = _snapshot_workspace(cwd)
        files_changed = _diff_snapshots(pre_snapshot, post_snapshot)

    def _collect_expected_paths(items: List[Dict[str, Any]]) -> List[str]:
        expected = []
        for item in items:
            for file_info in item.get("files", []) or []:
                path = file_info.get("path")
                if path:
                    expected.append(_normalize_path(path))
        seen = set()
        return [p for p in expected if not (p in seen or seen.add(p))]

    def _find_case_insensitive(root: str, file_name: str) -> List[str]:
        matches = []
        target = file_name.lower()
        for dirpath, dirs, files in os.walk(root):
            dirs[:] = [
                d
                for d in dirs
                if d
                not in {
                    ".artifacts",
                    ".git",
                    ".mcp",
                    "node_modules",
                    "__pycache__",
                    "venv",
                    ".venv",
                    "dist",
                    "build",
                    "target",
                }
            ]
            for file in files:
                if file.lower() == target:
                    rel = Path(dirpath) / file
                    matches.append(_normalize_path(str(rel.relative_to(root))))
        return matches

    def _validate_phase_files(root: str, expected_paths: List[str]) -> List[str]:
        errors = []
        for rel_path in expected_paths:
            full_path = Path(root) / rel_path
            if not full_path.exists() or not full_path.is_file():
                matches = _find_case_insensitive(root, Path(rel_path).name)
                if matches:
                    errors.append(f"misplaced:{rel_path}=>{matches[0]}")
                else:
                    errors.append(f"missing:{rel_path}")
                continue
            try:
                if full_path.stat().st_size == 0:
                    errors.append(f"empty:{rel_path}")
            except Exception:
                errors.append(f"unreadable:{rel_path}")
        return errors

    expected_paths = _collect_expected_paths(phase_items)
    if not files_changed and not expected_paths:
        scanned_files = _scan_workspace_files(cwd)
        if scanned_files:
            if existing_files:
                files_changed = [
                    path for path in scanned_files if path not in existing_files
                ]
            else:
                files_changed = scanned_files

    if files_changed:
        normalized_changed = {_normalize_path(p) for p in files_changed if p}
        existing_changed = set(artifacts.get("files_changed", []))
        existing_changed.update(normalized_changed)
        artifacts["files_changed"] = sorted(existing_changed)
    else:
        artifacts.setdefault("files_changed", [])

    item_validation_errors = _validate_phase_files(cwd, expected_paths) if expected_paths else []

    is_recovery = any(item.get("is_recovery") for item in phase_items)
    if is_recovery and files_changed and expected_paths:
        allowed = set(expected_paths)
        unexpected = [
            _normalize_path(path)
            for path in files_changed
            if _normalize_path(path) not in allowed
        ]
        if unexpected:
            item_validation_errors.append(
                f"unexpected_files:{', '.join(unexpected[:5])}"
            )

    hard_signal = bool(files_changed) or _diff_patch_has_content(
        artifacts.get("diff_patch", "")
    )
    if expected_paths and not item_validation_errors:
        hard_signal = True

    # IMPROVED: Analyze errors from Codex to detect quoting/heredoc issues and binary garbage
    codex_errors = result.get("errors", []) if result else []
    quoting_errors = [e for e in codex_errors if any(
        pattern in e for pattern in ["heredoc_failed", "command_parse_error", "command_failed:\""]
    )]
    binary_garbage_errors = [e for e in codex_errors if "binary_garbage" in e]

    # If binary garbage was detected, this is a CRITICAL failure - don't count those files
    if binary_garbage_errors:
        logger.error(
            "[Coder] CRITICAL: Binary garbage detected in generated files. "
            "This indicates hallucinated base64 content. Files were deleted."
        )
        logs["coder_binary_garbage"] = "true"
        # Force failure to trigger recovery
        success = False

    # Count successfully created files vs expected
    created_files_count = len(files_changed) if files_changed else 0
    expected_files_count = len(expected_paths) if expected_paths else 0

    # Partial success: some files created even if errors occurred (but NOT if binary garbage)
    partial_success = created_files_count > 0 and expected_files_count > 0 and not binary_garbage_errors
    success_ratio = created_files_count / max(expected_files_count, 1)

    if quoting_errors:
        logger.warning(
            "[Coder] Detected %d quoting/heredoc errors | created=%d/%d files | ratio=%.1f%%",
            len(quoting_errors),
            created_files_count,
            expected_files_count,
            success_ratio * 100,
        )
        logs["coder_quoting_errors"] = str(len(quoting_errors))

    if item_validation_errors or not hard_signal:
        success = False

    if not success and item_validation_errors:
        logs["coder_item_validation_errors"] = "; ".join(item_validation_errors[:10])

    # Store partial success info for smarter retry decisions (as strings for Pydantic)
    logs["coder_files_created"] = str(created_files_count)
    logs["coder_files_expected"] = str(expected_files_count)
    logs["coder_success_ratio"] = f"{success_ratio:.2f}"

    retry_key = f"{phase_span}:{current_item.get('item_number')}"
    if success:
        if retry_key in item_retry_counts:
            item_retry_counts.pop(retry_key, None)
    else:
        item_retry_counts[retry_key] = item_retry_counts.get(retry_key, 0) + 1
        max_retries = int(os.getenv("CODER_ITEM_MAX_RETRIES", "2"))
        no_progress = not files_changed and not hard_signal

        # IMPROVED RETRY LOGIC:
        # 1. If we have partial success (>50% files created), let validator handle missing files
        # 2. If we have quoting errors but made progress, don't retry - let recovery handle it
        # 3. Only abort if zero progress after max retries

        should_skip_retry = False

        if partial_success and success_ratio >= 0.5:
            # More than half the files created - validator can recover the rest
            should_skip_retry = True
            logs["coder_skip_retry_reason"] = f"Partial success {success_ratio:.0%}, letting validator recover"
            logger.info(
                "[Coder] Partial success (%.0f%%) - skipping retry, validator will recover missing files",
                success_ratio * 100,
            )
        elif quoting_errors and partial_success:
            # Quoting errors but some files created - new prompts won't help, need recovery
            should_skip_retry = True
            logs["coder_skip_retry_reason"] = f"Quoting errors with partial success, recovery needed"
            logger.info(
                "[Coder] Quoting errors detected with partial success - skipping retry",
            )

        if should_skip_retry:
            # Mark as "success" for phase progression, validator will create recovery items
            success = True
            logs["coder_forced_continue"] = "true"
        elif item_retry_counts[retry_key] >= max_retries or no_progress:
            abort_coding = True
            logs["coder_abort_reason"] = (
                f"Retry budget exceeded for {retry_key}"
                if item_retry_counts[retry_key] >= max_retries
                else f"No progress on {retry_key}"
            )

    cache_set = set(existing_files)
    cache_set.update(artifacts.get("files_changed", []))
    artifacts["existing_files_cache"] = sorted(cache_set)

    phase_titles = [
        item.get("title", f"Item {item.get('item_number')}")
        for item in phase_items
    ]
    next_index = current_item_index
    if success:
        completed_items.extend(phase_titles)
        next_index = current_item_index + len(phase_items)

    logger.info(
        "[Coder] Item %s completed=%s | next_index=%s | total_items=%s | remaining=%s",
        current_item.get("item_number"),
        success,
        next_index,
        len(plan_items),
        len(plan_items) - next_index,
    )

    _emit(
        "developer.coder_item_completed",
        {
            "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
            "item_number": current_item.get("item_number"),
            "item_title": current_item.get("title"),
            "success": success,
            "next_index": next_index,
            "total_items": len(plan_items),
            "remaining_items": len(plan_items) - next_index,
        },
    )

    _emit(
        "developer.coder_completed",
        {
            "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
            "success": success,
            "summary": summary,
            "events_path": artifacts.get("codex_events"),
            "diff_patch": artifacts.get("diff_patch"),
            "files_changed": artifacts.get("files_changed", []),
        },
    )

    # CRITICAL FIX: Preserve recovery_attempts and previous_missing_files from state
    # Validator sets these values, and coder MUST preserve them
    # Otherwise recovery counter resets to 0 causing infinite loop
    duration = time.perf_counter() - start_time
    observe_node_duration(
        node="coder",
        duration=duration,
        success=success,
    )
    record_node_duration(state.get("thread_id"), "coder", duration, success)
    return {
        "logs": logs,
        "artifacts": artifacts,
        "summary": summary,
        "success": success,
        "current_item_index": next_index,  # Move to next item when successful
        "completed_items": completed_items,  # Update completed list when successful
        "needs_retry": (not success) and not abort_coding,
        "abort_coding": abort_coding,
        "item_retry_counts": item_retry_counts,
        "recovery_attempts": state.get("recovery_attempts", 0),  # CRITICAL: Preserve counter
        "previous_missing_files": state.get("previous_missing_files", []),  # CRITICAL: Track progress
    }
