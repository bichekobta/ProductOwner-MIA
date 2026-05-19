"""Code documentation builder.

Generates comprehensive markdown documentation from workspace code.
"""

from pathlib import Path
from typing import Dict, List, Any
import re


def build_code_documentation(
    workspace_dir: str,
    project_name: str,
    technical_specifications: Dict[str, Any],
    files_to_commit: List[Dict[str, str]],
) -> Dict[str, str]:
    """Build comprehensive code documentation.

    Args:
        workspace_dir: Workspace directory path
        project_name: Project name
        technical_specifications: Technical specs including stack
        files_to_commit: List of files with path and content

    Returns:
        Dictionary with markdown documentation:
        - "PROJECT_OVERVIEW.md": High-level overview
        - "CODE_REFERENCE.md": Detailed code reference
        - "API_DOCUMENTATION.md": API docs (if applicable)
    """
    from datetime import datetime

    # Categorize files
    categorized_files = _categorize_files(files_to_commit)

    # Extract technical stack
    stack = technical_specifications.get("stack", [])
    if isinstance(stack, str):
        stack = [stack]
    elif not isinstance(stack, list):
        stack = []

    # Build directory tree
    dir_tree = _build_directory_tree(files_to_commit)

    # Detect API endpoints
    api_endpoints = _detect_api_endpoints(files_to_commit)

    # Generate timestamp
    timestamp = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")

    # Build PROJECT_OVERVIEW.md
    project_overview = _build_project_overview(
        project_name=project_name,
        timestamp=timestamp,
        stack=stack,
        categorized_files=categorized_files,
        dir_tree=dir_tree,
        files_count=len(files_to_commit),
    )

    # Build CODE_REFERENCE.md
    code_reference = _build_code_reference(
        project_name=project_name,
        timestamp=timestamp,
        categorized_files=categorized_files,
        files_to_commit=files_to_commit,
    )

    docs = {
        "PROJECT_OVERVIEW.md": project_overview,
        "CODE_REFERENCE.md": code_reference,
    }

    # Add API documentation if endpoints detected
    if api_endpoints:
        api_docs = _build_api_documentation(
            project_name=project_name,
            timestamp=timestamp,
            api_endpoints=api_endpoints,
        )
        docs["API_DOCUMENTATION.md"] = api_docs

    return docs


def _categorize_files(files: List[Dict[str, str]]) -> Dict[str, List[Dict]]:
    """Categorize files by type."""
    categories = {
        "configuration": [],
        "models": [],
        "controllers": [],
        "services": [],
        "database": [],
        "utilities": [],
        "frontend": [],
        "infrastructure": [],
        "tests": [],
        "documentation": [],
        "other": [],
    }

    for file_info in files:
        path = file_info.get("path", "")
        path_lower = path.lower()

        # Configuration files
        if any(name in path_lower for name in [
            "package.json", "tsconfig", "pyproject.toml", "requirements.txt",
            "pom.xml", "build.gradle", "cargo.toml", ".env", "config.json",
            "config.yaml", "settings.py", "application.properties"
        ]):
            categories["configuration"].append(file_info)

        # Infrastructure
        elif any(name in path_lower for name in [
            "dockerfile", "docker-compose", "run.sh", "run.bat", ".dockerignore"
        ]):
            categories["infrastructure"].append(file_info)

        # Models/Entities
        elif any(part in path_lower for part in [
            "/models/", "/entities/", "/schemas/", "/domain/"
        ]):
            categories["models"].append(file_info)

        # Controllers/Routes
        elif any(part in path_lower for part in [
            "/controllers/", "/routes/", "/api/", "/handlers/"
        ]):
            categories["controllers"].append(file_info)

        # Services
        elif any(part in path_lower for part in [
            "/services/", "/use-cases/", "/usecases/", "/business/"
        ]):
            categories["services"].append(file_info)

        # Database
        elif any(part in path_lower for part in [
            "/repositories/", "/database/", "/migrations/", "/db/"
        ]):
            categories["database"].append(file_info)

        # Utilities
        elif any(part in path_lower for part in [
            "/utils/", "/helpers/", "/lib/", "/common/"
        ]):
            categories["utilities"].append(file_info)

        # Frontend
        elif any(part in path_lower for part in [
            "/components/", "/pages/", "/views/", "/templates/", "/public/", "/static/"
        ]):
            categories["frontend"].append(file_info)

        # Tests
        elif any(name in path_lower for name in [
            ".test.", ".spec.", "/tests/", "/test/", "__tests__"
        ]):
            categories["tests"].append(file_info)

        # Documentation
        elif path_lower.endswith(".md") or "/docs/" in path_lower:
            categories["documentation"].append(file_info)

        # Other
        else:
            categories["other"].append(file_info)

    # Remove empty categories
    return {k: v for k, v in categories.items() if v}


def _build_directory_tree(files: List[Dict[str, str]]) -> str:
    """Generate ASCII directory tree."""
    if not files:
        return "No files"

    # Build tree structure
    tree = {}
    for file_info in files:
        path = file_info.get("path", "")
        parts = path.split("/")

        current = tree
        for part in parts[:-1]:  # Directories
            if part not in current:
                current[part] = {}
            current = current[part]

        # File (leaf)
        if parts:
            current[parts[-1]] = None

    # Format as ASCII tree
    lines = []
    _format_tree(tree, lines, "", True)
    return "\n".join(lines)


def _format_tree(tree: Dict, lines: List[str], prefix: str, is_last: bool):
    """Recursively format tree structure."""
    items = sorted(tree.items(), key=lambda x: (x[1] is None, x[0]))

    for idx, (name, subtree) in enumerate(items):
        is_last_item = idx == len(items) - 1

        # Add current item
        connector = "└── " if is_last_item else "├── "
        lines.append(f"{prefix}{connector}{name}")

        # Recurse for directories
        if subtree is not None:
            extension = "    " if is_last_item else "│   "
            _format_tree(subtree, lines, prefix + extension, is_last_item)


def _detect_api_endpoints(files: List[Dict[str, str]]) -> List[Dict[str, Any]]:
    """Detect API endpoints from code."""
    endpoints = []

    # Patterns for different frameworks
    patterns = {
        "express": [
            r'(?:router|app)\.(get|post|put|delete|patch)\([\'"]([^\'"]+)[\'"]',
            r'@(?:Get|Post|Put|Delete|Patch)\([\'"]([^\'"]+)[\'"]\)',
        ],
        "fastapi": [
            r'@app\.(get|post|put|delete|patch)\([\'"]([^\'"]+)[\'"]\)',
            r'@router\.(get|post|put|delete|patch)\([\'"]([^\'"]+)[\'"]\)',
        ],
        "spring": [
            r'@(?:Get|Post|Put|Delete|Patch)Mapping\([\'"]([^\'"]+)[\'"]\)',
            r'@RequestMapping\([\'"]([^\'"]+)[\'"]\)',
        ],
    }

    for file_info in files:
        path = file_info.get("path", "")
        content = file_info.get("content", "")

        # Skip if not a code file
        if not any(path.endswith(ext) for ext in [".ts", ".js", ".py", ".java", ".go"]):
            continue

        # Try all patterns
        for framework, pattern_list in patterns.items():
            for pattern in pattern_list:
                matches = re.finditer(pattern, content)
                for match in matches:
                    if len(match.groups()) == 2:
                        method = match.group(1).upper()
                        route = match.group(2)
                    else:
                        method = "GET"  # Default
                        route = match.group(1)

                    endpoints.append({
                        "method": method,
                        "path": route,
                        "file": path,
                        "framework": framework,
                    })

    # Remove duplicates
    unique_endpoints = []
    seen = set()
    for ep in endpoints:
        key = (ep["method"], ep["path"])
        if key not in seen:
            seen.add(key)
            unique_endpoints.append(ep)

    return sorted(unique_endpoints, key=lambda x: (x["path"], x["method"]))


def _build_project_overview(
    project_name: str,
    timestamp: str,
    stack: List[str],
    categorized_files: Dict[str, List[Dict]],
    dir_tree: str,
    files_count: int,
) -> str:
    """Build PROJECT_OVERVIEW.md content."""
    lines = [
        f"# {project_name} - Project Overview\n",
        f"**Generated by IA-Factory Developer Agent**  ",
        f"**Date**: {timestamp}\n",
        "---\n",
        "## Project Information\n",
        f"- **Total Files**: {files_count}",
        f"- **Documentation Generated**: {timestamp}",
        f"- **Status**: ✅ Development Completed\n",
    ]

    # Technology Stack
    if stack:
        lines.append("## Technology Stack\n")
        for tech in stack:
            lines.append(f"- {tech}")
        lines.append("")

    # Architecture Overview
    lines.append("## Architecture Overview\n")
    lines.append("The project is organized into the following categories:\n")

    for category, files in categorized_files.items():
        category_name = category.replace("_", " ").title()
        lines.append(f"### {category_name} ({len(files)} files)\n")

        if category == "configuration":
            lines.append("Core configuration files that define project settings, dependencies, and build configuration.\n")
        elif category == "models":
            lines.append("Data models and entities that represent the business domain.\n")
        elif category == "controllers":
            lines.append("API controllers and route handlers that process HTTP requests.\n")
        elif category == "services":
            lines.append("Business logic layer containing use cases and domain services.\n")
        elif category == "database":
            lines.append("Database access layer including repositories and migrations.\n")
        elif category == "utilities":
            lines.append("Helper functions and utility modules used across the application.\n")
        elif category == "frontend":
            lines.append("Frontend components, views, and static assets.\n")
        elif category == "infrastructure":
            lines.append("Deployment and infrastructure configuration (Docker, scripts).\n")
        elif category == "tests":
            lines.append("Test files for ensuring code quality and correctness.\n")
        elif category == "documentation":
            lines.append("Project documentation and guides.\n")

    # Directory Structure
    lines.append("## Directory Structure\n")
    lines.append("```")
    lines.append(dir_tree)
    lines.append("```\n")

    # Getting Started
    lines.append("## Getting Started\n")
    lines.append("### Prerequisites\n")
    if any("docker" in f.get("path", "").lower() for f in categorized_files.get("infrastructure", [])):
        lines.append("- Docker and Docker Compose installed\n")

    lines.append("### Running the Project\n")
    has_docker = any("docker-compose" in f.get("path", "").lower() for f in categorized_files.get("infrastructure", []))
    has_run_script = any("run.sh" in f.get("path", "").lower() or "run.bat" in f.get("path", "").lower() for f in categorized_files.get("infrastructure", []))

    if has_docker:
        lines.append("Using Docker Compose:")
        lines.append("```bash")
        lines.append("docker-compose up -d")
        lines.append("```\n")

    if has_run_script:
        lines.append("Using run scripts:")
        lines.append("```bash")
        lines.append("# Linux/Mac")
        lines.append("./run.sh")
        lines.append("")
        lines.append("# Windows")
        lines.append("run.bat")
        lines.append("```\n")

    lines.append("For detailed setup instructions, see the main README.md file.\n")

    return "\n".join(lines)


def _build_code_reference(
    project_name: str,
    timestamp: str,
    categorized_files: Dict[str, List[Dict]],
    files_to_commit: List[Dict[str, str]],
) -> str:
    """Build CODE_REFERENCE.md content."""
    lines = [
        f"# {project_name} - Code Reference\n",
        f"**Generated by IA-Factory Developer Agent**  ",
        f"**Date**: {timestamp}\n",
        "---\n",
        "## Table of Contents\n",
    ]

    # Table of contents
    for idx, category in enumerate(categorized_files.keys(), 1):
        category_name = category.replace("_", " ").title()
        lines.append(f"{idx}. [{category_name}](#{category.replace('_', '-')})")

    lines.append("")

    # Detailed file documentation
    for category, files in categorized_files.items():
        category_name = category.replace("_", " ").title()
        lines.append(f"## {category_name}\n")

        for file_info in sorted(files, key=lambda x: x.get("path", "")):
            path = file_info.get("path", "")
            content = file_info.get("content", "")

            lines.append(f"### `{path}`\n")

            # Extract first comment or docstring as description
            description = _extract_file_description(content, path)
            if description:
                lines.append(f"**Description**: {description}\n")

            # File size
            lines.append(f"**Size**: {len(content)} characters\n")

            # Detect key elements
            key_elements = _extract_key_elements(content, path)
            if key_elements:
                lines.append("**Key Elements**:")
                for element in key_elements[:10]:  # Limit to 10
                    lines.append(f"- `{element}`")
                lines.append("")

        lines.append("---\n")

    return "\n".join(lines)


def _extract_file_description(content: str, path: str) -> str:
    """Extract description from file content."""
    lines_list = content.split("\n")

    # Look for first comment or docstring
    for i, line in enumerate(lines_list[:20]):  # Check first 20 lines
        line = line.strip()

        # Python docstring
        if '"""' in line:
            desc_lines = []
            in_docstring = True
            for j in range(i, min(i + 10, len(lines_list))):
                desc_line = lines_list[j].strip()
                if j > i and '"""' in desc_line:
                    break
                desc_lines.append(desc_line.replace('"""', '').strip())
            return " ".join(desc_lines).strip()

        # Single-line comment
        if line.startswith("//") or line.startswith("#"):
            comment = line.lstrip("/#").strip()
            if len(comment) > 10:  # Meaningful comment
                return comment

    # Default description based on filename
    filename = path.split("/")[-1]
    return f"{filename} implementation"


def _extract_key_elements(content: str, path: str) -> List[str]:
    """Extract key functions, classes, or exports from file."""
    elements = []

    # Python classes and functions
    if path.endswith(".py"):
        elements.extend(re.findall(r'class\s+(\w+)', content))
        elements.extend(re.findall(r'def\s+(\w+)', content))

    # TypeScript/JavaScript
    elif path.endswith((".ts", ".js", ".tsx", ".jsx")):
        elements.extend(re.findall(r'class\s+(\w+)', content))
        elements.extend(re.findall(r'function\s+(\w+)', content))
        elements.extend(re.findall(r'const\s+(\w+)\s*=', content))
        elements.extend(re.findall(r'export\s+(?:const|function|class)\s+(\w+)', content))

    # Java
    elif path.endswith(".java"):
        elements.extend(re.findall(r'class\s+(\w+)', content))
        elements.extend(re.findall(r'interface\s+(\w+)', content))
        elements.extend(re.findall(r'public\s+\w+\s+(\w+)\s*\(', content))

    # Go
    elif path.endswith(".go"):
        elements.extend(re.findall(r'type\s+(\w+)\s+struct', content))
        elements.extend(re.findall(r'func\s+(\w+)', content))

    return list(dict.fromkeys(elements))  # Remove duplicates, preserve order


def _build_api_documentation(
    project_name: str,
    timestamp: str,
    api_endpoints: List[Dict[str, Any]],
) -> str:
    """Build API_DOCUMENTATION.md content."""
    lines = [
        f"# {project_name} - API Documentation\n",
        f"**Generated by IA-Factory Developer Agent**  ",
        f"**Date**: {timestamp}\n",
        "---\n",
        f"## Overview\n",
        f"This API has {len(api_endpoints)} endpoints.\n",
        "## Endpoints\n",
    ]

    # Group by path
    grouped = {}
    for ep in api_endpoints:
        path = ep["path"]
        if path not in grouped:
            grouped[path] = []
        grouped[path].append(ep)

    for path in sorted(grouped.keys()):
        endpoints = grouped[path]
        lines.append(f"### `{path}`\n")

        for ep in endpoints:
            method = ep["method"]
            file = ep["file"]

            # Method badge
            method_badge = {
                "GET": "🟢",
                "POST": "🟡",
                "PUT": "🔵",
                "DELETE": "🔴",
                "PATCH": "🟣",
            }.get(method, "⚪")

            lines.append(f"#### {method_badge} {method}\n")
            lines.append(f"**Defined in**: `{file}`\n")
            lines.append("**Description**: Auto-detected endpoint\n")

            # Example request
            lines.append("**Example Request**:")
            lines.append("```bash")

            if method == "GET":
                lines.append(f"curl -X {method} http://localhost:3000{path}")
            elif method in ["POST", "PUT", "PATCH"]:
                lines.append(f'curl -X {method} http://localhost:3000{path} \\')
                lines.append('  -H "Content-Type: application/json" \\')
                lines.append('  -d \'{"key": "value"}\'')
            else:
                lines.append(f"curl -X {method} http://localhost:3000{path}")

            lines.append("```\n")

        lines.append("---\n")

    return "\n".join(lines)
