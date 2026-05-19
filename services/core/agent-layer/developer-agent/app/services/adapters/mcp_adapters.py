from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List

logger = logging.getLogger(__name__)

CODEX_EXEC_TIMEOUT = int(os.getenv("CODEX_EXEC_TIMEOUT", "300"))


def _strip_outer_quotes(command: str) -> str:
    """Strip outer quotes from a command string if wrapped.

    Codex sometimes wraps entire commands in quotes like:
    '"python3 -c \"...\""' or "'python3 -c \"...\"'"

    This normalizes them for bash -lc execution.
    """
    if not command or len(command) < 2:
        return command

    stripped = command.strip()

    # Check for outer single or double quotes
    if (stripped.startswith('"') and stripped.endswith('"')) or \
       (stripped.startswith("'") and stripped.endswith("'")):
        # Only strip if it looks like wrapper quotes (contains spaces inside)
        inner = stripped[1:-1]
        if ' ' in inner:
            return inner

    return command
CODEX_BIN = os.getenv("CODEX_BIN", "/usr/local/bin/codex")
MAX_CODEX_EVENTS = int(os.getenv("CODEX_MAX_EVENTS", "200"))


def _build_codex_command(
    cwd: str, sandbox: str, approval_policy: str, model: str | None, base_instructions: str | None = None
) -> List[str]:
    cmd = [
        CODEX_BIN,
        "exec",
        "--skip-git-repo-check",
        "--json",
    ]
    if cwd:
        cmd.extend(["-C", cwd])
    if sandbox:
        cmd.extend(["-s", sandbox])
    if approval_policy:
        cmd.extend(["-c", f'ask_for_approval="{approval_policy}"'])
    if model:
        cmd.extend(["-m", model])
    if base_instructions:
        pass  # Will be handled in the prompt itself
    cmd.append("-")  # read prompt from stdin to avoid shell quoting edge cases
    return cmd


def _write_events_log(cwd: str, lines: List[str]) -> str:
    artifacts_dir = Path(cwd) / ".artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    log_path = artifacts_dir / "codex_exec.jsonl"
    log_path.write_text("\n".join(lines) + ("\n" if lines else ""))
    return str(log_path)


def _snapshot_workspace_files(cwd: str) -> Dict[str, Dict[str, float]]:
    snapshot: Dict[str, Dict[str, float]] = {}
    if not cwd or not os.path.exists(cwd):
        return snapshot
    for root, dirs, files in os.walk(cwd):
        dirs[:] = [
            d
            for d in dirs
            if d not in [".artifacts", ".git", ".mcp", "node_modules", "__pycache__"]
        ]
        for file in files:
            if file.endswith((".pyc", ".pyo")):
                continue
            path = Path(root) / file
            try:
                rel = str(path.relative_to(cwd))
                stat = path.stat()
                snapshot[rel] = {"mtime": stat.st_mtime, "size": stat.st_size}
            except Exception:
                continue
    return snapshot


def _diff_workspace_files(
    before: Dict[str, Dict[str, float]],
    after: Dict[str, Dict[str, float]],
) -> List[str]:
    changed: List[str] = []
    for path, meta in after.items():
        prev = before.get(path)
        if not prev:
            changed.append(path)
            continue
        if meta.get("mtime") != prev.get("mtime") or meta.get("size") != prev.get("size"):
            changed.append(path)
    return changed


def _run_codex_exec(
    prompt: str,
    cwd: str,
    approval_policy: str,
    sandbox: str,
    model: str | None,
    base_instructions: str | None = None,
) -> Dict[str, Any]:
    logger.info(
        f"[Codex] Starting execution | cwd={cwd} | sandbox={sandbox} | "
        f"approval_policy={approval_policy} | model={model} | timeout={CODEX_EXEC_TIMEOUT}s | "
        f"prompt_length={len(prompt)}"
    )
    
    stdout = ""
    stderr = ""
    process = None
    pre_snapshot = _snapshot_workspace_files(cwd)

    cmd = _build_codex_command(cwd, sandbox, approval_policy, model, base_instructions)
    logger.debug(f"[Codex] Command: {' '.join(cmd)}")

    final_prompt = prompt
    if base_instructions:
        final_prompt = f"{base_instructions}\n\n{prompt}"
        logger.debug(f"[Codex] Added base instructions ({len(base_instructions)} chars)")

    logger.info(f"[Codex] Creating subprocess...")
    process = subprocess.Popen(
        cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=cwd or None,
        env=os.environ.copy(),
    )

    logger.info(
        f"[Codex] Process started (PID: {process.pid}), waiting for completion (timeout: {CODEX_EXEC_TIMEOUT}s)..."
    )
    try:
        stdout, stderr = process.communicate(final_prompt, timeout=CODEX_EXEC_TIMEOUT)
        logger.info(
            f"[Codex] Process completed | returncode={process.returncode} | "
            f"stdout_lines={len(stdout.splitlines())} | stderr_length={len(stderr)}"
        )
    except subprocess.TimeoutExpired as exc:  # pragma: no cover - defensive guard
        logger.error(f"[Codex] Execution timed out after {CODEX_EXEC_TIMEOUT}s, killing process...")
        process.kill()
        raise RuntimeError("Codex execution timed out") from exc

    stdout_lines = [line for line in stdout.splitlines() if line.strip()]
    logger.info(f"[Codex] Processing {len(stdout_lines)} output lines...")
    
    events: List[Dict[str, Any]] = []
    total_events = 0
    final_message: str | None = None
    executed_commands: List[List[str]] = []
    errors: List[str] = []
    
    for line in stdout_lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        total_events += 1
        if len(events) < MAX_CODEX_EVENTS:
            events.append(event)
        
        event_type = event.get("type")
        item = event.get("item")
        if isinstance(item, dict):
            item_type = item.get("type")
            if item_type == "command_execution":
                command = item.get("command")
                if command:
                    executed_commands.append(command if isinstance(command, list) else [command])
                status = item.get("status")
                exit_code = item.get("exit_code")
                aggregated_output = item.get("aggregated_output", "")
                if isinstance(command, str):
                    stripped = command.strip()
                    # Detect wrapped commands but DON'T treat as error - just log for debugging
                    # The command will be normalized by _strip_outer_quotes before execution
                    if (
                        len(stripped) > 1
                        and stripped[0] == stripped[-1]
                        and stripped[0] in {"'", '"'}
                        and " " in stripped
                    ):
                        normalized = _strip_outer_quotes(stripped)
                        logger.debug(
                            "[Codex] Detected wrapped command, normalized: %s -> %s",
                            stripped[:50],
                            normalized[:50],
                        )
                # Detect multi-arg commands (list with >1 element suggests split issues)
                if isinstance(command, list) and len(command) > 1:
                    # Only warn, don't treat as error - Codex CLI may use list format legitimately
                    logger.debug(f"[Codex] Multi-arg command format: {command[:2]}...")

                # Detect heredoc/cat patterns that will fail in sandbox
                cmd_str = command if isinstance(command, str) else " ".join(command) if command else ""
                is_heredoc_pattern = any(pattern in cmd_str for pattern in ["<< '", '<<"', "<< \"", "cat >", "echo >"])

                if status == "failed" or (isinstance(exit_code, int) and exit_code != 0):
                    if is_heredoc_pattern:
                        errors.append(f"heredoc_failed:{cmd_str[:100]}")
                        logger.warning(f"[Codex] Heredoc pattern failed (expected): {cmd_str[:80]}...")
                    else:
                        errors.append(f"command_failed:{command}")

                # exit_code -1 with "No such file" = command not found OR argument parsing issue
                if (
                    isinstance(exit_code, int)
                    and exit_code == -1
                    and isinstance(aggregated_output, str)
                    and "No such file or directory" in aggregated_output
                ):
                    if is_heredoc_pattern or cmd_str.startswith('"') or cmd_str.startswith("'"):
                        # This is likely a quoting/parsing issue, not a missing command
                        errors.append(f"command_parse_error:{cmd_str[:100]}")
                        logger.error(
                            f"[Codex] Command parsing error (quotes/heredoc issue): {cmd_str[:80]}..."
                        )
                    else:
                        errors.append(f"command_not_found:{command}")
            elif item_type == "agent_message":
                final_message = item.get("text") or item.get("message") or final_message
        
        if event_type == "item.started" and isinstance(item, dict):
            if item.get("type") == "command_execution":
                command = item.get("command")
                if command:
                    executed_commands.append(command if isinstance(command, list) else [command])
        
        msg = event.get("msg")
        if isinstance(msg, dict):
            msg_type = msg.get("type")
            if msg_type == "agent_message":
                final_message = msg.get("message") or final_message
            elif msg_type == "exec_command_begin":
                command = msg.get("command")
                if isinstance(command, list):
                    executed_commands.append(command)
        
        if event.get("type") == "error":
            error_msg = event.get("message", "Unknown Codex error")
            errors.append(error_msg)
            logger.warning(f"[Codex] Error event: {error_msg}")

    logger.info(
        f"[Codex] Parsed results | events={total_events} | commands={len(executed_commands)} | "
        f"errors={len(errors)} | final_message={'present' if final_message else 'missing'}"
    )
    
    log_path = _write_events_log(cwd or os.getcwd(), stdout_lines)
    logger.info(f"[Codex] Events log saved to: {log_path}")
    
    if executed_commands and cwd:
        try:
            import os as os_module
            if os_module.path.exists(cwd):
                files_in_cwd = []
                for root, dirs, files in os_module.walk(cwd):
                    dirs[:] = [d for d in dirs if d not in ['.artifacts', '.git', '__pycache__']]
                    for file in files:
                        if not file.endswith(('.pyc', '.pyo')):
                            files_in_cwd.append(os_module.path.relpath(os_module.path.join(root, file), cwd))
                logger.info(f"[Codex] Files verification: {len(files_in_cwd)} files found in workspace")
                if len(files_in_cwd) > 0:
                    logger.debug(f"[Codex] Sample files created: {files_in_cwd[:10]}")
        except Exception as verify_exc:
            logger.debug(f"[Codex] Could not verify files (non-critical): {verify_exc}")

    post_snapshot = _snapshot_workspace_files(cwd)
    files_changed = _diff_workspace_files(pre_snapshot, post_snapshot)
    hard_signal = bool(files_changed)
    if executed_commands and not hard_signal:
        errors.append("no_files_changed")

    # Validate file content for corruption patterns (quoting artifacts and binary garbage)
    corruption_patterns = [
        (b"<\"'!DOCTYPE", b"<!DOCTYPE"),  # Corrupted HTML doctype
        (b"\"'`", b"`"),  # Corrupted markdown backticks
        (b"'\"'''", b"'''"),  # Corrupted triple quotes
        (b"\\\\n", b"\n"),  # Double-escaped newlines (should be actual newlines)
    ]

    # Extensions that should contain readable text
    text_extensions = {
        '.py', '.js', '.jsx', '.ts', '.tsx', '.java', '.go', '.rs', '.cpp', '.c', '.h',
        '.json', '.yaml', '.yml', '.md', '.txt', '.html', '.css', '.scss', '.sql',
        '.sh', '.bash', '.xml', '.toml', '.ini', '.cfg', '.env', '.gitignore'
    }

    corrupted_files = []
    binary_garbage_files = []

    if files_changed and cwd:
        for file_path in files_changed[:30]:  # Check first 30 files
            full_path = Path(cwd) / file_path
            if full_path.exists() and full_path.is_file():
                try:
                    content = full_path.read_bytes()
                    content_preview = content[:2000]  # First 2KB for pattern check

                    # Check for known corruption patterns
                    for bad_pattern, _ in corruption_patterns:
                        if bad_pattern in content_preview:
                            corrupted_files.append(f"{file_path}:{bad_pattern.decode('utf-8', errors='replace')}")
                            break

                    # Check for binary garbage in text files (hallucinated base64 decoded incorrectly)
                    file_ext = full_path.suffix.lower()
                    if file_ext in text_extensions and len(content) > 0:
                        # Count non-printable characters (excluding common whitespace)
                        non_printable = sum(1 for b in content[:1000] if b < 32 and b not in (9, 10, 13))
                        total_chars = min(len(content), 1000)

                        # If more than 10% non-printable, it's likely binary garbage
                        if total_chars > 0 and (non_printable / total_chars) > 0.10:
                            binary_garbage_files.append(file_path)
                            logger.error(
                                f"[Codex] BINARY GARBAGE detected in {file_path} | "
                                f"non_printable={non_printable}/{total_chars} ({non_printable/total_chars*100:.1f}%)"
                            )
                            # Delete the corrupted file
                            try:
                                full_path.unlink()
                                logger.warning(f"[Codex] Deleted corrupted file: {file_path}")
                            except Exception as del_exc:
                                logger.error(f"[Codex] Could not delete corrupted file {file_path}: {del_exc}")

                except Exception as read_exc:
                    logger.debug(f"[Codex] Could not validate {file_path}: {read_exc}")

    if corrupted_files:
        errors.append(f"corrupted_content:{';'.join(corrupted_files[:5])}")
        logger.warning(f"[Codex] Detected {len(corrupted_files)} files with corrupted content: {corrupted_files[:3]}")

    if binary_garbage_files:
        errors.append(f"binary_garbage:{';'.join(binary_garbage_files[:5])}")
        logger.error(
            f"[Codex] CRITICAL: {len(binary_garbage_files)} files contain binary garbage (hallucinated base64): "
            f"{binary_garbage_files[:5]}"
        )
        # Remove these from files_changed since they were deleted
        files_changed = [f for f in files_changed if f not in binary_garbage_files]

    success = (
        process.returncode == 0
        and final_message is not None
        and not errors
        and (hard_signal or not executed_commands)
    )
    logger.info(
        f"[Codex] Returning result | success={success} | returncode={process.returncode} | "
        f"has_commands={len(executed_commands) > 0} | has_errors={len(errors) > 0}"
    )
    
    return {
        "success": success,
        "summary": final_message,
        "commands": executed_commands,
        "events_path": log_path,
        "stdout": stdout,
        "stderr": stderr,
        "return_code": process.returncode,
        "errors": errors,
        "model_used": model,
        "events": events,
        "files_changed": files_changed,
    }


def call_codex_via_mcp(
    prompt: str, cwd: str, approval_policy: str, sandbox: str, model: str | None, base_instructions: str | None = None
) -> Dict[str, Any]:
    """Run Codex in non-interactive mode and surface execution details."""
    
    logger.info(
        f"[Codex] call_codex_via_mcp called | cwd={cwd} | sandbox={sandbox} | "
        f"approval_policy={approval_policy} | model={model}"
    )

    if not shutil.which(CODEX_BIN):
        logger.error("[Codex] CLI not found at %s", CODEX_BIN)
        raise RuntimeError(
            f"Codex CLI is not installed or not executable at {CODEX_BIN}"
        )
    
    logger.info("[Codex] CLI found, proceeding with execution")

    models_to_try: List[str | None] = [model] if model else [None]
    if model:
        models_to_try.append(None)
    
    logger.info(f"[Codex] Will try {len(models_to_try)} model(s): {models_to_try}")

    last_result: Dict[str, Any] | None = None
    for idx, candidate in enumerate(models_to_try, 1):
        logger.info(f"[Codex] Attempt {idx}/{len(models_to_try)} with model: {candidate}")
        result = _run_codex_exec(prompt, cwd, approval_policy, sandbox, candidate, base_instructions)
        if result.get("success"):
            logger.info(f"[Codex] Success on attempt {idx} with model {candidate}")
            return result
        logger.warning(
            f"[Codex] Attempt {idx} failed | success={result.get('success')} | "
            f"errors={result.get('errors', [])}"
        )
        last_result = result
        if candidate is not None and any(
            "Unsupported model" in err for err in result.get("errors", [])
        ):
            continue
        if candidate is None:
            break

    if last_result is None:
        logger.error("[Codex] No result after all attempts")
        raise RuntimeError("Codex execution could not be started")

    commands_executed = last_result.get("commands") or []
    has_executed_commands = len(commands_executed) > 0
    
    logger.info(
        f"[Codex] Final evaluation | has_commands={has_executed_commands} | "
        f"commands_count={len(commands_executed)} | errors={len(last_result.get('errors', []))}"
    )
    
    if has_executed_commands:
        logger.info(f"[Codex] Returning result with {len(commands_executed)} executed commands")
        return last_result

    error_messages = last_result.get("errors") or []
    stderr_msg = last_result.get("stderr", "").strip()
    details = "; ".join(msg for msg in error_messages if msg)
    if stderr_msg:
        details = f"{details}; {stderr_msg}" if details else stderr_msg
    log_path = last_result.get("events_path")
    if log_path:
        details = f"{details} (see {log_path})" if details else f"See {log_path} for details"
    
    logger.error(f"[Codex] No commands executed, raising error: {details}")
    raise RuntimeError(details or "Codex run failed")
