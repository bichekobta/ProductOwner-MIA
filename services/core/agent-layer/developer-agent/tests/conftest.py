"""Pytest configuration and shared fixtures for developer-agent tests.

This module provides common fixtures and configuration for all tests.
"""

import pytest
import tempfile
import shutil
from pathlib import Path
from typing import Dict, List, Any
from unittest.mock import Mock, MagicMock


@pytest.fixture
def tmp_workspace(tmp_path):
    """Create a temporary workspace directory for testing.

    Yields:
        Path: Temporary workspace directory path
    """
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    yield workspace
    # Cleanup is automatic with tmp_path


@pytest.fixture
def sample_project_name():
    """Provide a standard test project name."""
    return "Test Calculator API"


@pytest.fixture
def sample_project_description():
    """Provide a standard test project description."""
    return "A RESTful API for performing basic mathematical calculations"


@pytest.fixture
def sample_technical_specifications():
    """Provide sample technical specifications."""
    return {
        "stack": ["Node.js", "Express", "SQLite"],
        "features": ["Addition", "Subtraction", "Multiplication", "Division"],
        "architecture": "MVC",
    }


@pytest.fixture
def sample_plan_items():
    """Provide sample development plan items."""
    return [
        {
            "item_number": 1,
            "title": "Project Setup",
            "goal": "Initialize Node.js project with Express",
            "files": [
                {"path": "package.json", "action": "create", "purpose": "Project configuration"},
                {"path": "src/server.js", "action": "create", "purpose": "Server entry point"}
            ],
            "dependencies": "None",
            "validation": "npm install runs successfully"
        },
        {
            "item_number": 2,
            "title": "Database Layer",
            "goal": "Setup SQLite database and models",
            "files": [
                {"path": "src/models/calculation.js", "action": "create", "purpose": "Calculation model"},
                {"path": "src/database/db.js", "action": "create", "purpose": "Database connection"}
            ],
            "dependencies": "Item 1",
            "validation": "Database initializes without errors"
        },
        {
            "item_number": 3,
            "title": "API Endpoints",
            "goal": "Create REST API endpoints",
            "files": [
                {"path": "src/routes/calculate.js", "action": "create", "purpose": "Calculator routes"},
                {"path": "src/controllers/calculate.js", "action": "create", "purpose": "Calculator controller"}
            ],
            "dependencies": "Item 1, Item 2",
            "validation": "API endpoints respond correctly"
        },
    ]


@pytest.fixture
def sample_files_to_commit():
    """Provide sample files for commit."""
    return [
        {
            "path": "package.json",
            "content": '{"name": "calculator-api", "version": "1.0.0"}'
        },
        {
            "path": "src/server.js",
            "content": "const express = require('express');\nconst app = express();\napp.listen(3000);"
        },
        {
            "path": "src/models/calculation.js",
            "content": "class Calculation { constructor(op, a, b, result) { this.operation = op; } }"
        },
        {
            "path": "src/database/db.js",
            "content": "const sqlite3 = require('sqlite3');\nconst db = new sqlite3.Database(':memory:');"
        },
        {
            "path": "src/routes/calculate.js",
            "content": "router.post('/api/calculate', calculateController.calculate);"
        },
        {
            "path": "src/controllers/calculate.js",
            "content": "exports.calculate = (req, res) => { res.json({ result: 0 }); };"
        },
        {
            "path": "README.md",
            "content": "# Calculator API\n\nA simple calculator REST API."
        },
        {
            "path": "Dockerfile",
            "content": "FROM node:18\nWORKDIR /app\nCOPY . .\nRUN npm install\nCMD [\"node\", \"src/server.js\"]"
        },
    ]


@pytest.fixture
def sample_qdrant_chunks():
    """Provide sample Qdrant context chunks."""
    return [
        {
            "content": "User Story: As a user, I want to perform basic calculations",
            "metadata": {"source": "requirements.md", "score": 0.95}
        },
        {
            "content": "The API should support addition, subtraction, multiplication, and division",
            "metadata": {"source": "requirements.md", "score": 0.92}
        },
        {
            "content": "Results should be stored in a database for history tracking",
            "metadata": {"source": "technical_spec.md", "score": 0.88}
        },
    ]


@pytest.fixture
def sample_jira_tasks():
    """Provide sample Jira tasks."""
    return [
        {
            "key": "CALC-1",
            "summary": "Create calculator API",
            "description": "Build a REST API that supports basic mathematical operations",
            "priority": "High",
            "status": "In Progress"
        },
        {
            "key": "CALC-2",
            "summary": "Add calculation history",
            "description": "Store all calculations in database for later retrieval",
            "priority": "Medium",
            "status": "To Do"
        },
    ]


@pytest.fixture
def sample_confluence_docs():
    """Provide sample Confluence documentation."""
    return [
        {
            "title": "Calculator API Specification",
            "content": """
# Calculator API Specification

## Endpoints

### POST /api/calculate
Performs a mathematical calculation.

**Request Body:**
```json
{
  "operation": "add",
  "operand_a": 5,
  "operand_b": 3
}
```

**Response:**
```json
{
  "result": 8,
  "operation": "add"
}
```
            """,
            "url": "https://confluence.example.com/calc-api-spec"
        },
    ]


@pytest.fixture
def sample_minio_artifacts():
    """Provide sample MinIO artifacts."""
    return [
        {
            "name": "architecture.mmd",
            "content": """
graph TD
    A[Client] --> B[API Gateway]
    B --> C[Calculator Service]
    C --> D[SQLite Database]
            """,
            "size": 150
        },
        {
            "name": "requirements_v2.md",
            "content": "# Requirements\n\n- Support basic operations\n- Store history\n- REST API",
            "size": 80
        },
    ]


@pytest.fixture
def mock_agent_state():
    """Provide a mock agent state for testing graph nodes."""
    return {
        "project_id": "test-project-123",
        "project_name": "Test Calculator API",
        "project_description": "A test calculator API",
        "thread_id": "thread-456",
        "session_id": "session-789",
        "user_id": "user-001",
        "notification_email": "test@example.com",
        "technical_specifications": {
            "stack": ["Node.js", "Express", "SQLite"]
        },
        "development_plan": "",
        "plan_items": [],
        "completed_items": [],
        "current_item_index": 0,
        "files_to_commit": [],
        "logs": {},
        "artifacts": {},
        "github_config": {
            "owner": "testorg",
            "repo": "test-repo",
            "auto_create_pr": False
        },
        "minio_bucket": "test-bucket",
    }


@pytest.fixture
def mock_llm_response():
    """Provide a mock LLM response for composer."""
    return """
# Development Plan: Test Calculator API

## 1. PROJECT OVERVIEW
A simple calculator REST API built with Node.js and Express.

## 2. ACCEPTANCE CRITERIA
- API accepts mathematical operations
- Results are returned correctly
- Operations are stored in database

## 3. EXECUTABLE ITEMS

### ITEM 1: Project Setup
**Goal:** Initialize Node.js project with Express framework
**Files:**
- package.json (create) - Project configuration and dependencies
- src/server.js (create) - Express server entry point
**Dependencies:** None
**Validation:** npm install completes successfully, server starts

### ITEM 2: Calculator Logic
**Goal:** Implement calculation service
**Files:**
- src/services/calculator.js (create) - Calculation logic
**Dependencies:** Item 1
**Validation:** Unit tests pass

### ITEM 3: Infrastructure
**Goal:** Docker setup and documentation
**Files:**
- Dockerfile (create) - Container configuration
- docker-compose.yml (create) - Service orchestration
- README.md (create) - Project documentation
- run.sh (create) - Linux startup script
- run.bat (create) - Windows startup script
**Dependencies:** Item 1, Item 2
**Validation:** Docker build succeeds, container runs
    """


@pytest.fixture
def mock_codex_result():
    """Provide a mock Codex execution result."""
    return {
        "success": True,
        "files_created": 5,
        "commands_executed": 12,
        "errors": [],
        "events_path": "/workspace/test/.artifacts/codex_exec.jsonl"
    }


@pytest.fixture
def mock_minio_client():
    """Provide a mock MinIO client."""
    client = MagicMock()
    client.bucket_exists.return_value = True
    client.put_object.return_value = Mock(version_id="v1")
    client.list_objects.return_value = []
    return client


@pytest.fixture
def mock_github_client():
    """Provide a mock GitHub client."""
    client = MagicMock()
    client.create_repository.return_value = {
        "success": True,
        "repo_url": "https://github.com/test/repo"
    }
    client.push_code.return_value = {
        "success": True,
        "commit_sha": "abc123",
        "branch_url": "https://github.com/test/repo/tree/main"
    }
    return client


# Pytest configuration hooks

def pytest_configure(config):
    """Configure pytest with custom settings."""
    config.addinivalue_line(
        "markers", "unit: Unit tests for individual components"
    )
    config.addinivalue_line(
        "markers", "integration: Integration tests for workflows"
    )
    config.addinivalue_line(
        "markers", "slow: Tests that take significant time"
    )
    config.addinivalue_line(
        "markers", "requires_minio: Tests requiring MinIO connection"
    )
    config.addinivalue_line(
        "markers", "requires_llm: Tests requiring LLM API calls"
    )
    config.addinivalue_line(
        "markers", "requires_docker: Tests requiring Docker"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection to add markers automatically."""
    for item in items:
        # Add 'unit' marker to tests in tests/unit/
        if "tests/unit/" in str(item.fspath):
            item.add_marker(pytest.mark.unit)

        # Add 'integration' marker to tests in tests/integration/
        if "tests/integration/" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
