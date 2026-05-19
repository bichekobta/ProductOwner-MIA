"""Validator node for developer agent.

Validates completeness of generated code.
"""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Any, Dict, List

from app.services.graph.graph_state import AgentState
from app.services.graph.graph_utils import _emit
from app.observability.metrics import increment_recovery_attempts, observe_node_duration
from app.observability.run_metrics import record_node_duration

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def validator(state: AgentState) -> Dict[str, Any]:
    """
    Validates that ALL files from the development plan were generated.
    If critical files are missing, triggers automatic recovery by re-executing coder.
    
    VALIDATION STRATEGY:
    1. Extract expected files from development plan (FILE BLUEPRINT section)
    2. Check filesystem for existence of each file
    3. Categorize missing files by priority (critical vs optional)
    4. If critical files missing: generate recovery prompt and re-execute coder
    5. Return validation results and updated state
    """
    import os
    import re
    import time
    from pathlib import Path
    
    start_time = time.perf_counter()

    def _finalize(payload: Dict[str, Any], ok: bool) -> Dict[str, Any]:
        payload.setdefault("needs_retry", False)
        payload.setdefault("abort_coding", False)
        payload.setdefault("item_retry_counts", state.get("item_retry_counts", {}))
        duration = time.perf_counter() - start_time
        observe_node_duration(
            node="validator",
            duration=duration,
            success=ok,
        )
        record_node_duration(state.get("thread_id"), "validator", duration, ok)
        return payload

    logger.info(
        "[Validator] Starting validation | thread=%s",
        state.get("thread_id"),
    )
    
    _emit(
        "developer.validator_started",
        {"thread_id": state.get("thread_id")},
    )
    
    logs = state.get("logs", {}).copy()
    artifacts = state.get("artifacts", {}).copy()
    development_plan = state.get("development_plan", "")
    project_id = state.get("project_id")
    base_workspace_dir = os.getenv("WORKSPACE_DIR")
    
    if not base_workspace_dir:
        logs["validator_error"] = "WORKSPACE_DIR not configured"
        return _finalize({"logs": logs, "artifacts": artifacts}, ok=False)
    
    if project_id:
        workspace_dir = os.path.join(base_workspace_dir, project_id)
    else:
        workspace_dir = base_workspace_dir
    
    workspace_path = Path(workspace_dir)
    
    if not workspace_path.exists():
        logs["validator_warning"] = f"Workspace directory does not exist: {workspace_dir}"
        logger.warning(f"[Validator] Workspace not found: {workspace_dir}")
        return _finalize({"logs": logs, "artifacts": artifacts}, ok=False)
    
    expected_files = []
    
    file_patterns = [
        r"(?:^|\n)\s*[-*•]\s*`?([a-zA-Z0-9_/.-]+\.(?:py|js|ts|jsx|tsx|java|go|rs|yml|yaml|json|md|txt|sh|bat|sql|env|gitignore|dockerfile))`?",
        r"(?:^|\n)\s*\d+\.\s*`?([a-zA-Z0-9_/.-]+\.(?:py|js|ts|jsx|tsx|java|go|rs|yml|yaml|json|md|txt|sh|bat|sql|env|gitignore|dockerfile))`?",
        r"`([a-zA-Z0-9_/.-]+\.(?:py|js|ts|jsx|tsx|java|go|rs|yml|yaml|json|md|txt|sh|bat|sql|env|gitignore|dockerfile))`",
    ]
    
    for pattern in file_patterns:
        matches = re.findall(pattern, development_plan, re.MULTILINE | re.IGNORECASE)
        expected_files.extend(matches)
    
    seen = set()
    expected_files = [f for f in expected_files if not (f in seen or seen.add(f))]
    
    logger.info(
        "[Validator] Extracted %d expected files from plan",
        len(expected_files),
    )
    
    if not expected_files:
        logs["validator_info"] = "No files extracted from plan (plan may be unstructured)"
        logger.warning("[Validator] Could not extract file list from development plan")
        return _finalize({"logs": logs, "artifacts": artifacts}, ok=True)
    
    missing_files = []
    existing_files = []
    
    for file_path in expected_files:
        normalized = file_path.lstrip("./")
        full_path = workspace_path / normalized
        
        if full_path.exists() and full_path.is_file():
            existing_files.append(normalized)
        else:
            missing_files.append(normalized)
    
    total_files = len(expected_files)
    existing_count = len(existing_files)
    missing_count = len(missing_files)
    completeness_pct = (existing_count / total_files * 100) if total_files > 0 else 0
    
    logger.info(
        "[Validator] File check complete | total=%d | existing=%d | missing=%d | completeness=%.1f%%",
        total_files,
        existing_count,
        missing_count,
        completeness_pct,
    )
    
    mandatory_infrastructure = [
        'Dockerfile',
        'docker-compose.yml',
        'README.md',
        'run.sh',
        'run.bat',
    ]

    missing_infrastructure = []
    for infra_file in mandatory_infrastructure:
        possible_paths = [
            infra_file,
            f"./{infra_file}",
            infra_file.lower(),
        ]

        found = False
        for possible_path in possible_paths:
            normalized = possible_path.lstrip("./")
            full_path = workspace_path / normalized
            if full_path.exists() and full_path.is_file():
                found = True
                break

        if not found:
            missing_infrastructure.append(infra_file)

    if missing_infrastructure:
        logger.error(
            "[Validator]  CRITICAL: Missing infrastructure files | files=%s",
            ", ".join(missing_infrastructure)
        )

    def _normalize_path(path: str) -> str:
        return path.replace("\\", "/").lstrip("./")

    def _find_case_insensitive(workspace: Path, file_name: str) -> List[str]:
        matches = []
        target = file_name.lower()
        for dirpath, dirs, files in os.walk(workspace):
            dirs[:] = [
                d
                for d in dirs
                if d not in {".git", ".venv", "venv", "node_modules", ".artifacts", "dist", "build"}
            ]
            for file in files:
                if file.lower() == target:
                    rel = Path(dirpath) / file
                    matches.append(_normalize_path(str(rel.relative_to(workspace))))
        return matches

    misplaced_infrastructure = []
    for infra_file in mandatory_infrastructure:
        expected_path = workspace_path / infra_file
        if expected_path.exists():
            continue
        matches = _find_case_insensitive(workspace_path, infra_file)
        for match in matches:
            misplaced_infrastructure.append(f"{infra_file}=>{match}")

    if misplaced_infrastructure:
        logs["validator_infra_misplaced"] = ", ".join(misplaced_infrastructure[:10])
        logger.warning(
            "[Validator] Infrastructure files present with unexpected path/casing: %s",
            ", ".join(misplaced_infrastructure[:5]),
        )

    stack_entrypoints = {
        "node": ["package.json"],
        "node.js": ["package.json"],
        "express": ["package.json"],
        "vue": ["index.html"],
        "react": ["index.html"],
        "angular": ["index.html"],
        "python": ["main.py", "app.py"],
        "flask": ["app.py"],
        "django": ["manage.py"],
        "fastapi": ["main.py"],
        "java": ["pom.xml", "build.gradle"],
        "spring": ["pom.xml", "build.gradle"],
        "go": ["go.mod"],
        "rust": ["Cargo.toml"],
    }

    technical_specifications = state.get("technical_specifications", {}) or {}
    stack_candidates = []
    if isinstance(technical_specifications, dict):
        stack_candidates = technical_specifications.get("stack", []) or []
    if isinstance(stack_candidates, str):
        stack_candidates = [stack_candidates]
    stack_tokens = [str(s).lower() for s in stack_candidates if s]

    missing_entrypoints = []
    if stack_tokens:
        for token in stack_tokens:
            for key, required_files in stack_entrypoints.items():
                if key in token:
                    for req_file in required_files:
                        full_path = workspace_path / req_file
                        if not full_path.exists():
                            missing_entrypoints.append(req_file)
                        else:
                            mismatched = _find_case_insensitive(
                                workspace_path, req_file
                            )
                            for match in mismatched:
                                if _normalize_path(match) != _normalize_path(req_file):
                                    logs["validator_entrypoint_misplaced"] = (
                                        logs.get("validator_entrypoint_misplaced", "")
                                        + (", " if logs.get("validator_entrypoint_misplaced") else "")
                                        + f"{req_file}=>{match}"
                                    )

    critical_keywords = ['model', 'service', 'route', 'controller', 'main', 'index', 'app', 'server', 'api']
    critical_extensions = ['.py', '.js', '.ts', '.java', '.go', '.rs']

    critical_missing = []
    optional_missing = []

    for file_path in missing_files:
        file_lower = file_path.lower()
        is_critical = (
            any(kw in file_lower for kw in critical_keywords) or
            any(file_path.endswith(ext) for ext in critical_extensions)
        )

        if is_critical:
            critical_missing.append(file_path)
        else:
            optional_missing.append(file_path)

    critical_missing.extend(missing_infrastructure)
    critical_missing.extend(missing_entrypoints)
    
    validation_result = {
        "total_files": total_files,
        "existing_files": existing_count,
        "missing_files": missing_count,
        "completeness_percentage": round(completeness_pct, 1),
        "critical_missing": critical_missing,
        "optional_missing": optional_missing,
        "missing_infrastructure": missing_infrastructure,  #  FASE 7.4
        "missing_entrypoints": missing_entrypoints,
        "validated_at": time.time(),
    }

    def _validate_infra_sanity(workspace: Path) -> List[str]:
        issues = []
        dockerfile = workspace / "Dockerfile"
        if dockerfile.exists():
            try:
                content = dockerfile.read_text(encoding="utf-8")
                if "FROM" not in content:
                    issues.append("Dockerfile missing FROM")

                # Images that already have CMD/ENTRYPOINT defined - don't require explicit CMD
                # These base images are designed to run without additional CMD/ENTRYPOINT
                images_with_builtin_cmd = {
                    "nginx", "httpd", "apache", "redis", "postgres", "mysql",
                    "mongo", "mariadb", "memcached", "elasticsearch", "rabbitmq",
                    "traefik", "caddy", "haproxy", "envoy",
                }

                # Extract base image from FROM instruction
                from_match = re.search(r"FROM\s+([^\s:]+)", content, re.IGNORECASE)
                base_image = ""
                if from_match:
                    base_image = from_match.group(1).lower()
                    # Handle image names like "nginx:alpine" -> "nginx"
                    base_image = base_image.split("/")[-1]  # Handle org/image format

                # Only require CMD/ENTRYPOINT if NOT using a base image with builtin CMD
                needs_cmd = not any(img in base_image for img in images_with_builtin_cmd)
                if needs_cmd and "CMD" not in content and "ENTRYPOINT" not in content:
                    issues.append("Dockerfile missing CMD/ENTRYPOINT")

                if "WORKDIR" not in content and "COPY" not in content:
                    issues.append("Dockerfile missing WORKDIR/COPY")
            except Exception:
                issues.append("Dockerfile unreadable")

        compose_file = workspace / "docker-compose.yml"
        if compose_file.exists():
            try:
                raw = compose_file.read_text(encoding="utf-8")
                if "services:" not in raw:
                    issues.append("docker-compose.yml missing services section")
                else:
                    try:
                        import yaml

                        parsed = yaml.safe_load(raw)
                        if not isinstance(parsed, dict) or not parsed.get("services"):
                            issues.append("docker-compose.yml invalid services structure")
                    except Exception:
                        pass
            except Exception:
                issues.append("docker-compose.yml unreadable")

        run_sh = workspace / "run.sh"
        if run_sh.exists():
            try:
                content = run_sh.read_text(encoding="utf-8")
                if "docker compose" not in content and "docker-compose" not in content:
                    issues.append("run.sh missing docker compose command")
            except Exception:
                issues.append("run.sh unreadable")

        run_bat = workspace / "run.bat"
        if run_bat.exists():
            try:
                content = run_bat.read_text(encoding="utf-8")
                if "docker compose" not in content and "docker-compose" not in content:
                    issues.append("run.bat missing docker compose command")
            except Exception:
                issues.append("run.bat unreadable")

        if stack_tokens and missing_entrypoints:
            issues.append("Stack entrypoint missing")

        return issues

    infra_validation_errors = _validate_infra_sanity(workspace_path)
    if infra_validation_errors:
        validation_result["infra_validation_errors"] = infra_validation_errors
        logs["validator_infra_validation"] = "; ".join(infra_validation_errors[:10])
        logger.error(
            "[Validator] Infrastructure sanity checks failed | errors=%s",
            ", ".join(infra_validation_errors[:5]),
        )

    artifacts["validation_result"] = validation_result

    if missing_infrastructure:
        logger.error(
            "[Validator] Project is NOT RUNNABLE | missing_infrastructure=%d | files=%s",
            len(missing_infrastructure),
            missing_infrastructure
        )
    
    recovery_threshold = 85.0  # If < 85% complete, attempt recovery
    MAX_RECOVERY_ATTEMPTS = 3  # Maximum recovery cycles before forcing completion
    needs_recovery = (
        len(critical_missing) > 0
        and (completeness_pct < recovery_threshold or missing_infrastructure)
    ) or bool(infra_validation_errors)
    recovery_attempts = int(state.get("recovery_attempts", 0) or 0)

    # CRITICAL: Track missing files to detect if recovery is making progress
    previous_missing = set(state.get("previous_missing_files", []))
    current_missing_set = set(critical_missing)

    if needs_recovery:
        logger.warning(
            "[Validator] INCOMPLETE implementation detected | completeness=%.1f%% | critical_missing=%d | recovery_attempts=%d/%d",
            completeness_pct,
            len(critical_missing),
            recovery_attempts,
            MAX_RECOVERY_ATTEMPTS,
        )

        # Check if recovery is making progress
        if previous_missing == current_missing_set and recovery_attempts > 0:
            logger.error(
                "[Validator] RECOVERY NOT MAKING PROGRESS | same %d files missing | attempt=%d",
                len(current_missing_set),
                recovery_attempts,
            )
        elif len(current_missing_set) < len(previous_missing):
            logger.info(
                "[Validator] RECOVERY MADE PROGRESS | before=%d | after=%d missing files",
                len(previous_missing),
                len(current_missing_set),
            )

        logs["validator_status"] = f"INCOMPLETE: {missing_count} files missing ({completeness_pct:.1f}% complete) - Attempt {recovery_attempts}/{MAX_RECOVERY_ATTEMPTS}"
        logs["validator_recovery"] = f"Recovery attempt {recovery_attempts + 1}/{MAX_RECOVERY_ATTEMPTS}"
        
        _emit(
            "developer.validator_incomplete",
            {
                "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                "completeness": completeness_pct,
                "missing_count": missing_count,
                "critical_missing": len(critical_missing),
            },
        )
        
        if critical_missing:
            logs["validator_critical_missing"] = ", ".join(critical_missing[:10])
            logger.error(
                "[Validator] Critical files missing: %s",
                ", ".join(critical_missing[:5]),
            )

        if missing_infrastructure:
            logs["validator_missing_infrastructure"] = ", ".join(missing_infrastructure)
            logger.error(
                "[Validator]  MISSING INFRASTRUCTURE (Project NOT runnable): %s",
                ", ".join(missing_infrastructure),
            )
            logger.error(
                "[Validator] Without these files, 'docker compose up' will FAIL"
            )
    
    else:
        logger.info(
            "[Validator]  File validation PASSED | completeness=%.1f%% | all_critical_files_present",
            completeness_pct,
        )

        logs["validator_file_status"] = f"PASSED: {existing_count}/{total_files} files generated ({completeness_pct:.1f}%)"

        if optional_missing:
            logs["validator_optional_missing"] = f"{len(optional_missing)} optional files not generated"

    # CRITICAL FIX: Docker not available inside developer-agent container
    # Runtime validation with 'docker compose up' will ALWAYS fail
    # Disable by default to prevent infinite recovery loops
    runtime_validation_enabled = os.getenv("RUNTIME_VALIDATION_ENABLED", "false").lower() == "true"
    runtime_success = False
    runtime_logs = []

    if not missing_infrastructure and runtime_validation_enabled:
        logger.info(
            "[Validator]  Starting RUNTIME VALIDATION | workspace=%s",
            workspace_dir
        )

        import subprocess
        import time
        import requests

        try:
            logger.info("[Validator] Step 1: Running 'docker compose up --build -d'")
            runtime_logs.append("Running docker compose up --build -d")

            compose_process = subprocess.Popen(
                ["docker", "compose", "up", "--build", "-d"],
                cwd=workspace_dir,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            stdout, stderr = compose_process.communicate(timeout=300)  # 5 min timeout for build
            runtime_logs.append(f"Build stdout: {stdout[:500]}")
            if stderr:
                runtime_logs.append(f"Build stderr: {stderr[:500]}")

            if compose_process.returncode != 0:
                logger.error(
                    "[Validator]  docker compose up FAILED | returncode=%d | stderr=%s",
                    compose_process.returncode,
                    stderr[:200]
                )
                runtime_logs.append(f"ERROR: docker compose up failed with code {compose_process.returncode}")
                logs["validator_runtime_error"] = f"docker compose up failed: {stderr[:200]}"
            else:
                logger.info("[Validator]  docker compose up completed successfully")
                runtime_logs.append("docker compose up completed")

                logger.info("[Validator] Step 2: Waiting 15s for containers to start")
                runtime_logs.append("Waiting 15s for containers to stabilize")
                time.sleep(15)

                logger.info("[Validator] Step 3: Checking container status")
                ps_result = subprocess.run(
                    ["docker", "compose", "ps", "--format", "json"],
                    cwd=workspace_dir,
                    capture_output=True,
                    text=True,
                    timeout=30
                )

                if ps_result.returncode == 0:
                    import json
                    try:
                        containers = json.loads(ps_result.stdout) if ps_result.stdout.strip() else []
                        if not isinstance(containers, list):
                            containers = [containers]

                        running_containers = [c for c in containers if c.get("State") == "running"]
                        logger.info(
                            "[Validator] Container status | total=%d | running=%d",
                            len(containers),
                            len(running_containers)
                        )
                        runtime_logs.append(f"Containers: {len(containers)} total, {len(running_containers)} running")

                        if running_containers:
                            runtime_success = True
                            logs["validator_runtime_status"] = f"SUCCESS: {len(running_containers)} containers running"
                            logger.info("[Validator]  RUNTIME VALIDATION PASSED | containers_running=%d", len(running_containers))
                        else:
                            logs["validator_runtime_status"] = "FAILED: No containers running"
                            logger.error("[Validator]  RUNTIME VALIDATION FAILED | no_containers_running")
                    except json.JSONDecodeError:
                        runtime_logs.append(f"Could not parse docker compose ps output: {ps_result.stdout[:200]}")
                        logger.warning("[Validator] Could not parse container status")

                logger.info("[Validator] Step 4: Attempting health check on common ports")
                health_check_ports = [8080, 8000, 3000, 5000, 8501]  # Common app ports
                health_check_success = False

                for port in health_check_ports:
                    try:
                        response = requests.get(f"http://localhost:{port}", timeout=5)
                        if response.status_code < 500:  # Any response except 5xx means app is alive
                            logger.info(
                                "[Validator]  Health check PASSED | port=%d | status=%d",
                                port,
                                response.status_code
                            )
                            runtime_logs.append(f"Health check SUCCESS on port {port} (HTTP {response.status_code})")
                            logs["validator_health_check"] = f"SUCCESS: App responding on port {port}"
                            health_check_success = True
                            runtime_success = True
                            break
                    except requests.exceptions.RequestException:
                        continue  # Try next port

                if not health_check_success:
                    runtime_logs.append("Health check: No response on ports 8080, 8000, 3000, 5000, 8501")
                    logger.warning("[Validator]   Health check: App not responding on common ports")

                logger.info("[Validator] Step 5: Stopping containers (docker compose down)")
                subprocess.run(
                    ["docker", "compose", "down"],
                    cwd=workspace_dir,
                    capture_output=True,
                    timeout=60
                )
                runtime_logs.append("Stopped containers with docker compose down")

        except subprocess.TimeoutExpired:
            logger.error("[Validator]  docker compose command timed out")
            runtime_logs.append("ERROR: docker compose command timed out")
            logs["validator_runtime_error"] = "docker compose timed out (>5 min)"
        except Exception as e:
            logger.error("[Validator]  Runtime validation failed | error=%s", str(e))
            runtime_logs.append(f"ERROR: {str(e)}")
            logs["validator_runtime_error"] = str(e)

        artifacts["runtime_validation"] = {
            "enabled": True,
            "success": runtime_success,
            "logs": runtime_logs
        }

        if not runtime_success:
            logger.error("[Validator]  RUNTIME VALIDATION FAILED - Project does not start/run")
            logs["validator_status"] = "FAILED: Project does not run (docker compose up failed or containers stopped)"
            _emit(
                "developer.validator_runtime_failed",
                {
                    "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                    "error": logs.get("validator_runtime_error", "Unknown runtime error")
                },
            )
        else:
            logger.info("[Validator]  COMPLETE VALIDATION PASSED (files + runtime)")
            logs["validator_status"] = "PASSED: All files exist AND project runs successfully"
            _emit(
                "developer.validator_passed",
                {
                    "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                    "completeness": completeness_pct,
                    "files_generated": existing_count,
                    "total_expected": total_files,
                    "runtime_validated": True
                },
            )
    else:
        if missing_infrastructure:
            logger.info("[Validator] Skipping runtime validation (missing infrastructure)")
        else:
            logger.info("[Validator] Runtime validation disabled (RUNTIME_VALIDATION_ENABLED=false)")

        _emit(
            "developer.validator_passed",
            {
                "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                "completeness": completeness_pct,
                "files_generated": existing_count,
                "total_expected": total_files,
                "runtime_validated": False
            },
        )

    # CRITICAL DECISION POINT: Recovery or Force Completion?
    if needs_recovery:
        if recovery_attempts >= MAX_RECOVERY_ATTEMPTS:
            # MAX ATTEMPTS REACHED - FORCE COMPLETION
            logger.error(
                "[Validator] ⚠️  MAX RECOVERY ATTEMPTS REACHED | attempts=%d | FORCING COMPLETION",
                recovery_attempts,
            )
            logger.error(
                "[Validator] Still missing %d critical files: %s",
                len(critical_missing),
                ", ".join(critical_missing[:5]) + ("..." if len(critical_missing) > 5 else ""),
            )

            logs["validator_status"] = f"INCOMPLETE: Max recovery attempts ({MAX_RECOVERY_ATTEMPTS}) reached. Forcing completion with {completeness_pct:.1f}% completeness."
            logs["validator_missing_files"] = ", ".join(critical_missing[:10])  # Top 10 for debugging (as string)
            logs["validator_force_completion"] = "true"  # Must be string for Pydantic validation

            _emit(
                "developer.validator_max_recovery_reached",
                {
                    "thread_id": state.get("thread_id"),
                    "session_id": state.get("session_id"),
                    "recovery_attempts": recovery_attempts,
                    "missing_files_count": len(critical_missing),
                    "completeness": completeness_pct,
                    "action": "forcing_completion",
                },
            )

            # FORCE COMPLETION - NO MORE RECOVERY
            # CRITICAL FIX: Set success=True to ensure GitHub upload proceeds
            # Even though validation is incomplete, we must finalize with whatever was generated
            increment_recovery_attempts(success=False)
            return _finalize({
                "logs": logs,
                "artifacts": artifacts,
                "plan_items": state.get("plan_items", []),
                "recovery_attempts": recovery_attempts,
                "needs_recovery": False,  # CRITICAL: Stop recovery loop
                "force_completion": True,  # Signal to router/finalizer
                "success": True,  # CRITICAL: Ensure finalizer proceeds with GitHub upload
                "previous_missing_files": list(current_missing_set),  # Track for debugging
            }, ok=False)

        # CONTINUE WITH RECOVERY (attempts < MAX)
        logger.warning(
            "[Validator] Triggering recovery item | attempt=%d/%d",
            recovery_attempts + 1,
            MAX_RECOVERY_ATTEMPTS,
        )

        recovery_files = []
        for file_path in critical_missing[:15]:  # Limit to top 15 to avoid overwhelming Codex
            if not file_path:
                continue
            recovery_files.append(
                {"path": file_path, "action": "create", "purpose": "Critical file missing from validation"}
            )

        # Enhanced recovery prompt with specific files
        missing_files_list = "\n".join(f"  - {file}" for file in critical_missing[:10])
        recovery_item = {
            "item_number": len(state.get("plan_items", [])) + 1,
            "title": f"Recovery Attempt {recovery_attempts + 1}/{MAX_RECOVERY_ATTEMPTS}: Add Missing Critical Files",
            "goal": (
                f"CRITICAL RECOVERY: Create the following {len(critical_missing)} missing files:\n\n"
                f"{missing_files_list}\n\n"
                f"IMPORTANT INSTRUCTIONS:\n"
                f"1. Focus ONLY on creating these EXACT files\n"
                f"2. Use correct extensions (.json NOT .js for package.json, tsconfig.json)\n"
                f"3. Include minimal viable content - do not over-engineer\n"
                f"4. This is attempt {recovery_attempts + 1}/{MAX_RECOVERY_ATTEMPTS} - previous attempts failed\n"
                f"5. Create files with proper directory structure\n"
            ),
            "files": recovery_files,
            "dependencies": "ALL previous items",
            "validation": f"All {len(critical_missing)} missing critical files must exist after this recovery",
            "status": "pending",
            "is_recovery": True,
            "recovery_attempt": recovery_attempts + 1,
        }

        updated_plan_items = state.get("plan_items", []) + [recovery_item]

        increment_recovery_attempts(success=True)
        return _finalize({
            "logs": logs,
            "artifacts": artifacts,
            "plan_items": updated_plan_items,
            "current_item_index": len(updated_plan_items) - 1,
            "recovery_attempts": recovery_attempts + 1,
            "needs_recovery": True,
            "previous_missing_files": list(current_missing_set),  # Track for next validation
        }, ok=True)

    # Validation passed or no recovery needed
    return _finalize({
        "logs": logs,
        "artifacts": artifacts,
        "needs_recovery": False,
        "recovery_attempts": recovery_attempts,
        "previous_missing_files": list(current_missing_set) if needs_recovery else [],  # Track for monitoring
    }, ok=True)
