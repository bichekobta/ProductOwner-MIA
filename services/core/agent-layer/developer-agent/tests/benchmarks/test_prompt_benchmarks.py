"""Benchmarks for developer-agent prompt builders."""

from __future__ import annotations

import pytest

from app.prompts.composer_prompt import build_composer_prompt
from app.prompts.coder_prompt import build_coder_prompt


@pytest.fixture()
def sample_context() -> dict:
    return {
        "project_name": "Benchmark Project",
        "goal": "Build a simple API with documentation.",
        "constraints": ["Python 3.11", "FastAPI", "No external DB"],
        "recommended_stack": ["FastAPI", "Uvicorn", "Pydantic"],
        "quality_attributes": ["Performance", "Reliability"],
        "risks": ["Missing auth requirements"],
        "actions": ["Clarify auth policy", "Define error codes"],
        "jira_tasks": [
            {"key": "PROJ-1", "summary": "Add health endpoint"},
            {"key": "PROJ-2", "summary": "Document API usage"},
        ],
        "confluence_docs": [
            {"title": "API Guidelines", "content": "Use versioned endpoints."},
            {"title": "Deployment Notes", "content": "Use Docker."},
        ],
        "context_chunks": [
            {"text": "Existing service uses /v1 prefix and JSON responses."},
            {"text": "Logging should be structured."},
        ],
    }


@pytest.fixture()
def sample_plan_items() -> list:
    return [
        {
            "item_number": 1,
            "title": "API Skeleton",
            "goal": "Create FastAPI app and health endpoint",
            "files": [
                {"path": "app/main.py", "action": "create", "purpose": "API entrypoint"},
                {"path": "app/routers/health.py", "action": "create", "purpose": "Health route"},
            ],
            "dependencies": "None",
            "validation": "GET /healthz returns 200",
        },
        {
            "item_number": 2,
            "title": "Docs",
            "goal": "Add README with usage",
            "files": [
                {"path": "README.md", "action": "create", "purpose": "Usage guide"},
            ],
            "dependencies": "API Skeleton",
            "validation": "README includes curl example",
        },
    ]


@pytest.mark.benchmark
def test_build_composer_prompt_benchmark(benchmark, sample_context):
    result = benchmark(
        build_composer_prompt,
        project_name=sample_context["project_name"],
        goal=sample_context["goal"],
        constraints=sample_context["constraints"],
        recommended_stack=sample_context["recommended_stack"],
        quality_attributes=sample_context["quality_attributes"],
        risks=sample_context["risks"],
        actions=sample_context["actions"],
        jira_tasks=sample_context["jira_tasks"],
        confluence_docs=sample_context["confluence_docs"],
        context_chunks=sample_context["context_chunks"],
    )
    assert "PROJECT DEFINITION" in result


@pytest.mark.benchmark
def test_build_coder_prompt_benchmark(benchmark, sample_plan_items):
    current_item = sample_plan_items[0]
    result = benchmark(
        build_coder_prompt,
        mcp_name="Benchmark MCP",
        current_item=current_item,
        current_item_index=0,
        plan_items=sample_plan_items,
        completed_items=[],
        existing_files=[],
        development_plan="Plan placeholder",
        acceptance_criteria=["Must return 200"],
        technical_specifications={"stack": ["FastAPI"]},
        cwd="/workspace/bench",
    )
    assert "ITERATIVE IMPLEMENTATION" in result
