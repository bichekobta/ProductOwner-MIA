"""Unit tests for composer prompt builder.

Tests the composer_prompt module that generates prompts for the LLM composer.
"""

import pytest
from app.prompts.composer_prompt import build_composer_prompt


class TestComposerPrompt:
    """Test suite for composer prompt generation."""

    def test_build_composer_prompt_basic(self):
        """Test basic composer prompt generation."""
        # Setup
        project_name = "Calculator API"
        goal = "A simple REST API for basic calculations"
        constraints = ["Must be stateless", "RESTful design"]
        recommended_stack = ["Node.js", "Express", "SQLite"]

        # Execute
        result = build_composer_prompt(
            project_name=project_name,
            goal=goal,
            constraints=constraints,
            recommended_stack=recommended_stack,
            quality_attributes=None,
            risks=None,
            actions=None,
            jira_tasks=[],
            confluence_docs=[],
            context_chunks=[],
        )

        # Assert
        assert isinstance(result, str)
        assert len(result) > 100  # Should be substantial
        assert project_name in result
        assert goal in result

    def test_composer_prompt_includes_stack(self):
        """Test that prompt includes technology stack."""
        # Setup
        recommended_stack = ["Python", "FastAPI", "PostgreSQL", "Docker"]

        # Execute
        result = build_composer_prompt(
            project_name="Test",
            goal="Test project",
            constraints=[],
            recommended_stack=recommended_stack,
            quality_attributes=None,
            risks=None,
            actions=None,
            jira_tasks=[],
            confluence_docs=[],
            context_chunks=[],
        )

        # Assert
        assert "Python" in result or "PYTHON" in result
        assert "FastAPI" in result or "FASTAPI" in result
        assert "PostgreSQL" in result or "POSTGRESQL" in result
        assert "Docker" in result or "DOCKER" in result

    def test_composer_prompt_mandatory_format_instructions(self):
        """Test that prompt includes mandatory format instructions."""
        # Execute
        result = build_composer_prompt(
            project_name="Test",
            goal="Test",
            constraints=[],
            recommended_stack=[],
            quality_attributes=None,
            risks=None,
            actions=None,
            jira_tasks=[],
            confluence_docs=[],
            context_chunks=[],
        )

        # Assert critical format requirements
        assert "## 3. EXECUTABLE ITEMS" in result
        assert "### ITEM" in result
        assert "Goal:" in result or "goal:" in result or "GOAL:" in result
        assert "Files:" in result or "files:" in result or "FILES:" in result or "Files to create" in result
        assert "Validation:" in result or "validation:" in result or "VALIDATION:" in result

    def test_composer_prompt_includes_critical_warnings(self):
        """Test that prompt includes critical warnings and requirements."""
        # Execute
        result = build_composer_prompt(
            project_name="Test",
            goal="Test",
            constraints=[],
            recommended_stack=[],
            quality_attributes=None,
            risks=None,
            actions=None,
            jira_tasks=[],
            confluence_docs=[],
            context_chunks=[],
        )

        # Assert
        assert "CRITICAL" in result or "MUST" in result
        assert "EXECUTABLE ITEMS" in result
        # Should have checklist
        assert "checklist" in result.lower() or "1." in result

    def test_composer_prompt_final_item_requirements(self):
        """Test that prompt specifies final item requirements."""
        # Execute
        result = build_composer_prompt(
            project_name="Test",
            goal="Test",
            constraints=[],
            recommended_stack=["Node.js"],
            quality_attributes=None,
            risks=None,
            actions=None,
            jira_tasks=[],
            confluence_docs=[],
            context_chunks=[],
        )

        # Assert - Last item should include infrastructure files
        assert "Dockerfile" in result
        assert "docker-compose" in result or "docker-compose.yml" in result
        assert "README" in result or "README.md" in result
        assert "run.sh" in result or "run.bat" in result

    def test_composer_prompt_with_context_artifacts(self):
        """Test prompt generation with context artifacts."""
        # Setup
        context_chunks = [
            {"text": "User requirement: Add authentication", "score": 0.95},
            {"text": "Feature: User login and logout", "score": 0.90},
        ]
        jira_tasks = [
            {
                "key": "PROJ-123",
                "summary": "Implement user auth",
                "description": "Add JWT auth",
                "issue_type": "Story",
                "status": "In Progress",
                "priority": "High"
            },
        ]
        confluence_docs = [
            {"title": "API Spec", "content": "REST API specification..."},
        ]

        # Execute
        result = build_composer_prompt(
            project_name="Auth Service",
            goal="Authentication microservice",
            constraints=[],
            recommended_stack=["Node.js"],
            quality_attributes=None,
            risks=None,
            actions=None,
            jira_tasks=jira_tasks,
            confluence_docs=confluence_docs,
            context_chunks=context_chunks,
        )

        # Assert context is included
        assert "authentication" in result.lower() or "auth" in result.lower()
        assert "PROJ-123" in result

    def test_composer_prompt_empty_context(self):
        """Test prompt generation with empty context."""
        # Execute
        result = build_composer_prompt(
            project_name="Minimal Project",
            goal="Basic project",
            constraints=[],
            recommended_stack=[],
            quality_attributes=None,
            risks=None,
            actions=None,
            jira_tasks=[],
            confluence_docs=[],
            context_chunks=[],
        )

        # Assert
        assert isinstance(result, str)
        assert len(result) > 100
        assert "Minimal Project" in result
        assert "EXECUTABLE ITEMS" in result

    def test_composer_prompt_with_quality_attributes(self):
        """Test prompt includes quality attributes."""
        # Execute
        result = build_composer_prompt(
            project_name="Test",
            goal="Test",
            constraints=[],
            recommended_stack=[],
            quality_attributes=["High performance", "Scalable", "Secure"],
            risks=None,
            actions=None,
            jira_tasks=[],
            confluence_docs=[],
            context_chunks=[],
        )

        # Assert
        assert "High performance" in result or "performance" in result.lower()
        assert "Scalable" in result or "scalable" in result.lower()

    def test_composer_prompt_with_risks_and_actions(self):
        """Test prompt includes risks and actions."""
        # Execute
        result = build_composer_prompt(
            project_name="Test",
            goal="Test",
            constraints=[],
            recommended_stack=[],
            quality_attributes=None,
            risks=["Data loss risk", "Performance bottleneck"],
            actions=["Use transactions", "Add caching layer"],
            jira_tasks=[],
            confluence_docs=[],
            context_chunks=[],
        )

        # Assert
        assert "risk" in result.lower() or "Data loss" in result
        assert "action" in result.lower() or "transaction" in result.lower() or "caching" in result.lower()

    def test_composer_prompt_with_constraints(self):
        """Test prompt includes project constraints."""
        # Execute
        result = build_composer_prompt(
            project_name="Test",
            goal="Test",
            constraints=["Budget < $1000", "Timeline: 2 weeks", "Must use existing DB"],
            recommended_stack=[],
            quality_attributes=None,
            risks=None,
            actions=None,
            jira_tasks=[],
            confluence_docs=[],
            context_chunks=[],
        )

        # Assert
        assert "Budget" in result or "Timeline" in result or "existing DB" in result

    def test_composer_prompt_special_characters(self):
        """Test prompt handles special characters correctly."""
        # Execute
        result = build_composer_prompt(
            project_name="Test <&> Project",
            goal="Handle special chars: < > & \" '",
            constraints=["Must handle <xml> & JSON"],
            recommended_stack=[],
            quality_attributes=None,
            risks=None,
            actions=None,
            jira_tasks=[],
            confluence_docs=[],
            context_chunks=[],
        )

        # Assert - should not crash and should contain the text
        assert isinstance(result, str)
        assert len(result) > 100


@pytest.fixture
def sample_full_context():
    """Fixture providing complete context for testing."""
    return {
        "project_name": "E-commerce Platform",
        "goal": "Build a scalable e-commerce platform with user management, product catalog, and checkout",
        "constraints": ["Must support 10k concurrent users", "PCI compliance required"],
        "recommended_stack": ["Node.js", "Express", "MongoDB", "Redis", "Docker"],
        "quality_attributes": ["High availability", "Fast response times", "Secure"],
        "risks": ["Payment gateway integration complexity", "Scaling challenges"],
        "actions": ["Use queue for order processing", "Implement rate limiting"],
        "jira_tasks": [
            {
                "key": "ECOM-1",
                "summary": "User registration and login",
                "description": "Implement JWT-based authentication",
                "issue_type": "Story",
                "status": "In Progress",
                "priority": "High"
            },
            {
                "key": "ECOM-2",
                "summary": "Product catalog API",
                "description": "CRUD operations for products",
                "issue_type": "Story",
                "status": "To Do",
                "priority": "Medium"
            },
        ],
        "confluence_docs": [
            {
                "title": "API Architecture",
                "content": "The system follows RESTful principles with layered architecture..."
            },
        ],
        "context_chunks": [
            {"text": "Users should be able to browse products by category", "score": 0.98},
            {"text": "Shopping cart must persist across sessions", "score": 0.96},
            {"text": "Payment processing via Stripe integration", "score": 0.95},
        ],
    }


def test_composer_prompt_full_integration(sample_full_context):
    """Integration test with complete context."""
    # Execute
    result = build_composer_prompt(**sample_full_context)

    # Assert - comprehensive checks
    assert "E-commerce Platform" in result
    assert "ECOM-1" in result
    assert "ECOM-2" in result
    assert "MongoDB" in result or "MONGODB" in result
    assert "Docker" in result or "DOCKER" in result
    assert "## 3. EXECUTABLE ITEMS" in result
    assert "Dockerfile" in result
    assert "README" in result or "README.md" in result
    assert len(result) > 2000  # Should be comprehensive
