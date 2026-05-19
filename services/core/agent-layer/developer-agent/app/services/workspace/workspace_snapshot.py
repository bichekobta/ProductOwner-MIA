"""Workspace snapshot utilities for developer agent."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List


def build_workspace_snapshot(
    workspace_dir: str, max_sample: int = 12, max_bytes: int = 8192
) -> Dict[str, Any]:
    tree: Dict[str, Any] = {"name": ".", "path": ".", "type": "folder", "children": []}
    file_map: Dict[str, Dict[str, Any]] = {}
    sampled_files: List[Dict[str, Any]] = []

    root = Path(workspace_dir)
    if not root.exists():
        return {
            "tree": tree,
            "stats": {
                "total_files": 0,
                "total_directories": 0,
                "generated_at": datetime.utcnow().isoformat(),
            },
            "sampled_files": [],
        }

    ignore_dirs = {
        ".git",
        ".mcp",
        ".artifacts",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        "dist",
        "build",
        "target",
    }

    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in ignore_dirs]
        rel_dir = Path(dirpath).relative_to(root)
        current = tree
        if rel_dir != Path("."):
            parts = rel_dir.parts
            for i, part in enumerate(parts):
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

        for file in files:
            file_path = Path(dirpath) / file
            rel_path = file_path.relative_to(root).as_posix()
            size = file_path.stat().st_size
            current["children"].append(
                {"name": file, "path": rel_path, "type": "file", "size": size}
            )

            if len(sampled_files) < max_sample and size <= max_bytes:
                try:
                    content = file_path.read_text(encoding="utf-8")
                    sampled_files.append(
                        {
                            "path": rel_path,
                            "size": size,
                            "content": content[:max_bytes],
                        }
                    )
                except Exception:
                    continue

    def _count_nodes(node: Dict[str, Any]) -> tuple[int, int]:
        files_count = 0
        dirs_count = 0
        if node.get("type") == "file":
            files_count = 1
        elif node.get("type") == "folder":
            dirs_count = 1
            for child in node.get("children", []):
                f_count, d_count = _count_nodes(child)
                files_count += f_count
                dirs_count += d_count
        return files_count, dirs_count

    total_files, total_dirs = _count_nodes(tree)

    return {
        "tree": tree,
        "stats": {
            "total_files": total_files,
            "total_directories": total_dirs,
            "generated_at": datetime.utcnow().isoformat(),
        },
        "sampled_files": sampled_files,
    }
