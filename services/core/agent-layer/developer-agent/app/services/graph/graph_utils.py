"""Graph utility functions for developer agent.

Helper functions for progress emission, notification lookup, workspace management, etc.
Extracted from graph.py for better organization.
"""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from app.services.workspace.workspace_snapshot import build_workspace_snapshot

logger = logging.getLogger(__name__)

_progress_emitter: Optional[Callable[[str, Dict[str, Any]], None]] = None


def set_progress_emitter(
    emitter: Optional[Callable[[str, Dict[str, Any]], None]],
) -> None:
    """Set the global progress emitter function."""
    global _progress_emitter
    _progress_emitter = emitter


def _emit(event: str, payload: Dict[str, Any]) -> None:
    """Emit a progress event if emitter is configured."""
    if _progress_emitter is not None:
        try:
            _progress_emitter(event, payload)
        except Exception:
            pass


def _resolve_notification_email(session_id: Optional[str]) -> Optional[str]:
    """Best-effort lookup of notification_email from orchestrator/session API."""
    if not session_id:
        return None
    try:
        import httpx

        base_url = os.getenv("REST_API_URL", "http://rest-api:8000")
        with httpx.Client(timeout=3.0) as client:
            response = client.get(f"{base_url}/v1/sessions/{session_id}")
        if response.status_code != 200:
            return None
        payload = response.json()
        session = payload.get("session") or payload
        context = session.get("context") or {}
        if isinstance(context, str):
            try:
                import json

                context = json.loads(context)
            except Exception:
                context = {}
        return context.get("notification_email")
    except Exception:
        return None


def _run_async_task(coro):
    """
    Ejecuta una coroutine de forma segura, manejando casos donde ya existe un event loop.

    LangGraph puede ejecutar nodos en un contexto con event loop, por lo que necesitamos
    detectar si hay uno corriendo y usarlo, o crear uno nuevo si no existe.
    """
    try:
        loop = asyncio.get_running_loop()
        import threading

        result = None
        exception = None

        def run_in_thread():
            nonlocal result, exception
            new_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(new_loop)
            try:
                result = new_loop.run_until_complete(coro)
            except Exception as e:
                exception = e
            finally:
                new_loop.close()

        thread = threading.Thread(target=run_in_thread)
        thread.start()
        thread.join()

        if exception:
            raise exception
        return result

    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            asyncio.set_event_loop(loop)
            return loop.run_until_complete(coro)
        finally:
            loop.close()


def _infer_project_id_from_bucket(bucket: Optional[str]) -> Optional[str]:
    """Extract project ID from MinIO bucket name."""
    if not bucket:
        return None
    if bucket.startswith("proj-") and len(bucket) > 5:
        return bucket[5:]
    return None


def _bucket_from_project(project_id: Optional[str]) -> Optional[str]:
    """Generate MinIO bucket name from project ID."""
    if not project_id:
        return None
    prefix = os.getenv("MINIO_BUCKET_PREFIX", "proj-")
    return f"{prefix}{project_id}"


def _build_snapshot_from_files(
    files_to_commit: List[Dict[str, str]], max_sample: int = 12, max_bytes: int = 8192
) -> Dict[str, Any]:
    """
    Construye un snapshot del workspace desde la lista de archivos a commitear.
    Útil cuando el workspace local ya fue limpiado pero tenemos la lista de archivos.
    """
    tree: Dict[str, Any] = {"name": ".", "path": ".", "type": "folder", "children": []}
    file_map: Dict[str, Dict[str, Any]] = {}  # path -> node
    sampled_files: List[Dict[str, Any]] = []

    for file_info in files_to_commit:
        path = file_info.get("path", "")
        if not path:
            continue

        parts = path.split("/")
        current = tree

        for i, part in enumerate(parts[:-1]):
            dir_path = "/".join(parts[: i + 1])
            if dir_path not in file_map:
                dir_node = {
                    "name": part,
                    "path": dir_path,
                    "type": "folder",
                    "children": [],
                }
                file_map[dir_path] = dir_node
                current["children"].append(dir_node)
            current = file_map[dir_path]

        content = file_info.get("content", "")
        size = len(content.encode("utf-8")) if content else 0

        file_node = {
            "name": parts[-1],
            "path": path,
            "type": "file",
            "size": size,
        }
        current["children"].append(file_node)

        if len(sampled_files) < max_sample and size <= max_bytes:
            sampled_files.append(
                {
                    "path": path,
                    "size": size,
                    "content": content[:max_bytes]
                    if len(content) > max_bytes
                    else content,
                }
            )

    def count_nodes(node: Dict[str, Any]) -> tuple[int, int]:
        files = 0
        dirs = 0
        if node.get("type") == "file":
            files = 1
        elif node.get("type") == "folder":
            dirs = 1
            for child in node.get("children", []):
                f, d = count_nodes(child)
                files += f
                dirs += d
        return files, dirs

    total_files, total_dirs = count_nodes(tree)

    return {
        "tree": tree,
        "stats": {
            "total_files": total_files,
            "total_directories": total_dirs,
            "generated_at": datetime.utcnow().isoformat(),
        },
        "sampled_files": sampled_files,
    }


def _attach_workspace_snapshot(
    artifacts: Dict[str, Any],
    project_id: Optional[str] = None,
    files_to_commit: Optional[List[Dict[str, str]]] = None,
) -> None:
    """
    Crea un snapshot del workspace. Intenta desde el filesystem primero,
    si falla o no hay archivos, construye desde files_to_commit.
    """
    base_workspace_dir = os.getenv("WORKSPACE_DIR")

    if files_to_commit:
        try:
            snapshot = _build_snapshot_from_files(files_to_commit)
            artifacts["workspace_snapshot"] = snapshot
            stats = snapshot.get("stats", {})
            logger.info(
                "[DeveloperGraph] Workspace snapshot from files_to_commit | files=%s | dirs=%s",
                stats.get("total_files"),
                stats.get("total_directories"),
            )
            return
        except Exception as exc:
            logger.warning(
                "[DeveloperGraph] Failed to build snapshot from files_to_commit: %s",
                exc,
            )

    if not base_workspace_dir:
        return

    if project_id:
        workspace_dir = os.path.join(base_workspace_dir, project_id)
    else:
        workspace_dir = base_workspace_dir

    try:
        snapshot = build_workspace_snapshot(workspace_dir)
        artifacts["workspace_snapshot"] = snapshot
        stats = snapshot.get("stats", {})
        root = snapshot.get("tree") or {}
        children = root.get("children") or []
        preview = [child.get("path") or child.get("name") for child in children[:5]]
        logger.info(
            "[DeveloperGraph] Workspace snapshot | files=%s | dirs=%s | sample=%s",
            stats.get("total_files"),
            stats.get("total_directories"),
            preview,
        )
    except Exception as exc:  # pragma: no cover - defensive guard
        logger.warning("[DeveloperGraph] Workspace snapshot failed: %s", exc)


def _cleanup_workspace_dir(
    workspace_dir: str, logs: Dict[str, str], remove_entire_dir: bool = False
) -> None:
    """
    Limpia el workspace directory.

    Args:
        workspace_dir: Ruta del directorio a limpiar
        logs: Diccionario de logs para registrar el resultado
        remove_entire_dir: Si True, elimina la carpeta completa. Si False, solo limpia el contenido.
    """
    path = Path(workspace_dir)
    if not path.exists():
        logs["workspace_cleanup"] = "Workspace directory already removed"
        return

    if remove_entire_dir:
        try:
            base_workspace_dir = os.getenv("WORKSPACE_DIR", "/workspace")
            if str(path) != base_workspace_dir and path.parent == Path(
                base_workspace_dir
            ):
                shutil.rmtree(path)
                logs["workspace_cleanup"] = (
                    f"Removed entire project directory: {workspace_dir}"
                )
                logger.info(
                    f"[DeveloperGraph] Removed entire project directory: {workspace_dir}"
                )
                return
            else:
                logger.warning(
                    f"[DeveloperGraph] Safety check: Not removing {workspace_dir} (might be base workspace)"
                )
        except Exception as exc:
            logs["workspace_cleanup_error"] = f"Failed to remove directory: {str(exc)}"
            logger.error(
                f"[DeveloperGraph] Failed to remove directory {workspace_dir}: {exc}"
            )
            return

    protected = {".artifacts"}
    removed = 0
    errors: List[str] = []
    for child in path.iterdir():
        if child.name in protected:
            continue
        try:
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
            removed += 1
        except Exception as exc:
            errors.append(f"{child.name}: {exc}")
    logs["workspace_cleanup"] = f"Removed {removed} items from workspace"
    if errors:
        logs["workspace_cleanup_errors"] = "; ".join(errors[:3])


def _upload_workspace_artifacts(
    state: Dict[str, Any],
    artifacts: Dict[str, Any],
    logs: Dict[str, str],
    files_to_commit: Optional[List[Dict[str, str]]] = None,
) -> None:
    """
    Upload workspace artifacts to MinIO.
    
    Tries to upload from workspace directory first, falls back to files_to_commit if needed.
    """
    from app.services.workspace.workspace_uploader import upload_files_from_memory, upload_workspace_tree
    
    project_id = state.get("project_id")
    minio_bucket = state.get("minio_bucket") or _bucket_from_project(project_id)
    
    if not minio_bucket:
        logs["minio_upload"] = "Skipped (no bucket)"
        return

    base_workspace_dir = os.getenv("WORKSPACE_DIR")
    workspace_dir = None
    if base_workspace_dir and project_id:
        workspace_dir = os.path.join(base_workspace_dir, project_id)

    if workspace_dir and Path(workspace_dir).exists():
        try:
            result = upload_workspace_tree(
                base_dir=workspace_dir,
                bucket=minio_bucket,
                project_id=project_id,
                session_id=state.get("session_id"),
                thread_id=state.get("thread_id"),
                ignore_dirs=[".git", ".mcp", ".next", ".artifacts", "node_modules", "__pycache__"],
                ignore_files=[],
            )
            artifacts["workspace_upload"] = result
            logs["minio_upload"] = f"Uploaded {result.get('uploaded_count', 0)} files to MinIO"
            logger.info(
                "[DeveloperGraph] Uploaded workspace to MinIO | bucket=%s | files=%s",
                minio_bucket,
                result.get("uploaded_count"),
            )
            return
        except Exception as exc:
            logger.warning("[DeveloperGraph] Failed to upload from workspace: %s", exc)

    if files_to_commit:
        try:
            result = upload_files_from_memory(
                files=files_to_commit,
                bucket=minio_bucket,
                prefix=f"{project_id}/Developer",
            )
            artifacts["workspace_upload"] = result
            logs["minio_upload"] = f"Uploaded {result.get('uploaded_count', 0)} files from memory to MinIO"
            logger.info(
                "[DeveloperGraph] Uploaded files from memory to MinIO | bucket=%s | files=%s",
                minio_bucket,
                result.get("uploaded_count"),
            )
        except Exception as exc:
            logs["minio_upload_error"] = f"Failed: {str(exc)}"
            logger.error("[DeveloperGraph] MinIO upload from memory failed: %s", exc)


__all__ = [
    "set_progress_emitter",
    "_emit",
    "_resolve_notification_email",
    "_run_async_task",
    "_infer_project_id_from_bucket",
    "_bucket_from_project",
    "_build_snapshot_from_files",
    "_attach_workspace_snapshot",
    "_cleanup_workspace_dir",
    "_upload_workspace_artifacts",
]
