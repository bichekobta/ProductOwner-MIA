"""Unit tests for email template builders.

Tests the email_templates module that generates start and success notification emails.
"""

import pytest
from app.email_templates.start_email import build_start_email
from app.email_templates.success_email import build_success_email


class TestStartEmail:
    """Test suite for start email template."""

    def test_build_start_email_basic(self):
        """Test basic start email generation."""
        # Setup
        project_name = "Calculator API"
        plan_items = [
            {"title": "Setup Project", "description": "Initialize project structure"},
            {"title": "Implement API", "description": "Create REST endpoints"},
            {"title": "Add Tests", "description": "Write unit tests"},
        ]
        time_estimate = "2-3 hours"

        # Execute
        result = build_start_email(project_name, plan_items, time_estimate)

        # Assert
        assert isinstance(result, dict)
        assert "subject" in result
        assert "text_body" in result
        assert "html_body" in result
        assert project_name in result["subject"]
        assert project_name in result["text_body"]
        assert project_name in result["html_body"]

    def test_start_email_includes_all_items(self):
        """Test that start email includes all plan items."""
        # Setup
        plan_items = [
            {"title": "Item 1"},
            {"title": "Item 2"},
            {"title": "Item 3"},
        ]

        # Execute
        result = build_start_email("Test Project", plan_items, "1 hour")

        # Assert
        text = result["text_body"]
        html = result["html_body"]

        for item in plan_items:
            assert item["title"] in text
            assert item["title"] in html

    def test_start_email_shows_item_count(self):
        """Test that email shows total number of items."""
        # Setup
        plan_items = [{"title": f"Item {i}"} for i in range(7)]

        # Execute
        result = build_start_email("Multi-Item Project", plan_items, "5 hours")

        # Assert
        assert "7" in result["text_body"]
        assert "7" in result["html_body"]

    def test_start_email_truncates_long_list(self):
        """Test that email truncates very long item lists."""
        # Setup
        plan_items = [{"title": f"Item {i}", "description": f"Desc {i}"} for i in range(10)]

        # Execute
        result = build_start_email("Long Project", plan_items, "10 hours")

        # Assert
        # Should show first 5 items + "... and X more"
        text = result["text_body"]
        html = result["html_body"]

        assert "Item 0" in text
        assert "Item 4" in text
        assert "5 items más" in text or "5 más" in text
        assert "Item 0" in html
        assert "5 items más" in html or "5 más" in html

    def test_start_email_time_estimate(self):
        """Test that time estimate is included."""
        # Execute
        result = build_start_email("Time Test", [], "3-4 hours")

        # Assert
        assert "3-4 hours" in result["text_body"]
        assert "3-4 hours" in result["html_body"]

    def test_start_email_subject_format(self):
        """Test email subject format."""
        # Execute
        result = build_start_email("My Project", [], "1 hour")

        # Assert
        subject = result["subject"]
        assert "[IA-Factory]" in subject or "IA-Factory" in subject
        assert "Inicio" in subject or "desarrollo" in subject
        assert "My Project" in subject


class TestSuccessEmail:
    """Test suite for success email template."""

    def test_build_success_email_basic(self):
        """Test basic success email generation."""
        # Setup
        project_name = "Calculator API"
        files_count = 15
        commit_sha = "abc123def456"
        repo_url = "https://github.com/user/repo"
        branch_name = "feature/calculator"

        # Execute
        result = build_success_email(
            project_name=project_name,
            files_count=files_count,
            commit_sha=commit_sha,
            repo_url=repo_url,
            branch_name=branch_name,
        )

        # Assert
        assert isinstance(result, dict)
        assert "subject" in result
        assert "text_body" in result
        assert "html_body" in result
        assert project_name in result["subject"]

    def test_success_email_includes_all_data(self):
        """Test that success email includes all provided data."""
        # Setup
        project_name = "Test Project"
        files_count = 20
        commit_sha = "1234567890abcdef"
        repo_url = "https://github.com/test/repo"
        branch_name = "dev/feature"

        # Execute
        result = build_success_email(
            project_name=project_name,
            files_count=files_count,
            commit_sha=commit_sha,
            repo_url=repo_url,
            branch_name=branch_name,
        )

        # Assert
        text = result["text_body"]
        html = result["html_body"]

        assert str(files_count) in text
        assert commit_sha in text
        assert repo_url in text
        assert branch_name in text

        assert str(files_count) in html
        assert commit_sha in html
        assert repo_url in html
        assert branch_name in html

    def test_success_email_with_pr(self):
        """Test success email with pull request information."""
        # Execute
        result = build_success_email(
            project_name="PR Test",
            files_count=10,
            commit_sha="abc123",
            repo_url="https://github.com/test/repo",
            branch_name="feature/test",
            pr_url="https://github.com/test/repo/pull/42",
            pr_number="42",
        )

        # Assert
        text = result["text_body"]
        html = result["html_body"]

        assert "42" in text
        assert "pull/42" in text or "Pull Request" in text
        assert "42" in html
        assert "pull/42" in html

    def test_success_email_without_pr(self):
        """Test success email without pull request."""
        # Execute
        result = build_success_email(
            project_name="No PR Test",
            files_count=5,
            commit_sha="xyz789",
            repo_url="https://github.com/test/repo",
            branch_name="main",
        )

        # Assert
        text = result["text_body"]
        html = result["html_body"]

        # Should not mention PR
        assert "pull" not in text.lower() or "Pull Request" not in text
        # Should mention reviewing the branch
        assert "branch" in text.lower() or "main" in text

    def test_success_email_next_steps(self):
        """Test that email includes next steps section."""
        # Execute
        result = build_success_email(
            project_name="Steps Test",
            files_count=8,
            commit_sha="abc",
            repo_url="https://github.com/test/repo",
            branch_name="dev",
        )

        # Assert
        text = result["text_body"]
        html = result["html_body"]

        assert "Próximos pasos" in text or "Next steps" in text.lower()
        assert "Próximos pasos" in html or "Próximos Pasos" in html
        assert "prueba" in text.lower() or "test" in text.lower()

    def test_success_email_subject_format(self):
        """Test success email subject format."""
        # Execute
        result = build_success_email(
            project_name="Subject Test",
            files_count=1,
            commit_sha="x",
            repo_url="http://example.com",
            branch_name="main",
        )

        # Assert
        subject = result["subject"]
        assert "[IA-Factory]" in subject or "IA-Factory" in subject
        assert "Código generado" in subject or "generado" in subject
        assert "Subject Test" in subject

    def test_success_email_html_styling(self):
        """Test that HTML email has proper styling."""
        # Execute
        result = build_success_email(
            project_name="Style Test",
            files_count=5,
            commit_sha="abc",
            repo_url="https://github.com/test/repo",
            branch_name="main",
        )

        # Assert
        html = result["html_body"]

        assert "<html>" in html or "<!DOCTYPE html>" in html
        assert "<style>" in html
        assert "background" in html  # Has styling
        assert "color" in html

    def test_success_email_cta_buttons(self):
        """Test that HTML email has call-to-action buttons."""
        # Execute
        result = build_success_email(
            project_name="CTA Test",
            files_count=3,
            commit_sha="xyz",
            repo_url="https://github.com/test/repo",
            branch_name="feature",
            pr_url="https://github.com/test/repo/pull/1",
            pr_number="1",
        )

        # Assert
        html = result["html_body"]

        # Should have clickable links
        assert 'href="https://github.com/test/repo"' in html
        assert 'href="https://github.com/test/repo/pull/1"' in html


@pytest.fixture
def sample_plan_items():
    """Fixture providing sample plan items for email testing."""
    return [
        {
            "title": "Project Setup",
            "description": "Initialize Node.js project with dependencies"
        },
        {
            "title": "Database Configuration",
            "description": "Setup SQLite database and models"
        },
        {
            "title": "API Implementation",
            "description": "Create REST endpoints for calculator"
        },
        {
            "title": "Frontend Interface",
            "description": "Build simple HTML interface"
        },
        {
            "title": "Docker Setup",
            "description": "Create Dockerfile and docker-compose"
        },
    ]


def test_complete_start_email_flow(sample_plan_items):
    """Integration test for complete start email generation."""
    # Execute
    result = build_start_email(
        project_name="Complete Calculator API",
        plan_items=sample_plan_items,
        time_estimate="3-4 hours"
    )

    # Assert all components
    assert result["subject"]
    assert "Calculator API" in result["subject"]

    assert result["text_body"]
    assert "Complete Calculator API" in result["text_body"]
    assert "5" in result["text_body"]  # 5 items
    assert "3-4 hours" in result["text_body"]

    assert result["html_body"]
    assert "Complete Calculator API" in result["html_body"]
    assert all(item["title"] in result["html_body"] for item in sample_plan_items)


def test_complete_success_email_flow():
    """Integration test for complete success email generation."""
    # Execute
    result = build_success_email(
        project_name="Complete Calculator API",
        files_count=25,
        commit_sha="a1b2c3d4e5f6",
        repo_url="https://github.com/myorg/calculator-api",
        branch_name="feature/calculator-implementation",
        pr_url="https://github.com/myorg/calculator-api/pull/123",
        pr_number="123"
    )

    # Assert all components
    assert result["subject"]
    assert "Calculator API" in result["subject"]

    assert result["text_body"]
    assert "25" in result["text_body"]
    assert "a1b2c3d4e5f6" in result["text_body"]
    assert "calculator-api" in result["text_body"]
    assert "123" in result["text_body"]

    assert result["html_body"]
    assert "25" in result["html_body"]
    assert "a1b2c3d4e5f6" in result["html_body"]
    assert "pull/123" in result["html_body"]
