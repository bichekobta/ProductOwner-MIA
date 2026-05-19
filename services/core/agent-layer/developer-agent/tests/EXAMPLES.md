# Developer Agent Testing Examples

Practical examples for testing different components of the developer-agent.

## Table of Contents

1. [Quick Start](#quick-start)
2. [Documentation Builders](#documentation-builders)
3. [Email Templates](#email-templates)
4. [Prompt Builders](#prompt-builders)
5. [Graph Utilities](#graph-utilities)
6. [Integration Tests](#integration-tests)

## Quick Start

### Run Your First Test

```bash
# Navigate to developer-agent directory
cd services/core/agent-layer/developer-agent

# Run all tests
pytest

# Run with verbose output
pytest -v

# Run a specific test file
pytest tests/unit/test_code_documentation.py -v
```

### Expected Output

```
============================= test session starts ==============================
collected 15 items

tests/unit/test_code_documentation.py::TestCodeDocumentation::test_build_code_documentation_basic PASSED [ 6%]
tests/unit/test_code_documentation.py::TestCodeDocumentation::test_categorize_files PASSED [13%]
...

============================== 15 passed in 0.42s ===============================
```

## Documentation Builders

### Example 1: Testing Code Documentation Generation

```python
from app.documentation_builders import build_code_documentation

def test_simple_project_documentation():
    """Generate documentation for a simple Node.js project."""
    # Sample project files
    files = [
        {
            "path": "package.json",
            "content": '{"name": "my-app", "version": "1.0.0"}'
        },
        {
            "path": "src/index.js",
            "content": "const express = require('express');\nconst app = express();"
        },
        {
            "path": "README.md",
            "content": "# My Application\n\nA simple Node.js app"
        }
    ]

    # Generate documentation
    docs = build_code_documentation(
        workspace_dir="/tmp/test",
        project_name="My Application",
        technical_specifications={"stack": ["Node.js", "Express"]},
        files_to_commit=files
    )

    # Verify output
    assert "PROJECT_OVERVIEW.md" in docs
    assert "CODE_REFERENCE.md" in docs
    assert "My Application" in docs["PROJECT_OVERVIEW.md"]
    assert "Node.js" in docs["PROJECT_OVERVIEW.md"]
    assert "package.json" in docs["CODE_REFERENCE.md"]

    # Print the generated overview
    print("\n" + "="*50)
    print("Generated PROJECT_OVERVIEW.md:")
    print("="*50)
    print(docs["PROJECT_OVERVIEW.md"])
```

### Example 2: Testing with API Endpoints

```python
from app.documentation_builders import build_code_documentation

def test_api_documentation_generation():
    """Test API endpoint detection and documentation."""
    # Express.js routes file
    routes_file = {
        "path": "src/routes/users.js",
        "content": """
const express = require('express');
const router = express.Router();

// Get all users
router.get('/api/users', async (req, res) => {
    const users = await User.findAll();
    res.json(users);
});

// Create new user
router.post('/api/users', async (req, res) => {
    const user = await User.create(req.body);
    res.status(201).json(user);
});

// Update user
router.put('/api/users/:id', async (req, res) => {
    await User.update(req.body, { where: { id: req.params.id } });
    res.json({ success: true });
});

module.exports = router;
        """
    }

    docs = build_code_documentation(
        workspace_dir="/tmp/api-test",
        project_name="User API",
        technical_specifications={"stack": ["Node.js", "Express"]},
        files_to_commit=[routes_file]
    )

    # Verify API documentation was generated
    assert "API_DOCUMENTATION.md" in docs
    api_doc = docs["API_DOCUMENTATION.md"]

    # Check all endpoints are documented
    assert "/api/users" in api_doc
    assert "GET" in api_doc
    assert "POST" in api_doc
    assert "PUT" in api_doc
    assert "/:id" in api_doc

    print("\n" + "="*50)
    print("Generated API_DOCUMENTATION.md:")
    print("="*50)
    print(api_doc)
```

### Example 3: Testing Plan Documentation

```python
from app.documentation_builders import build_plan_documentation

def test_completed_plan_documentation():
    """Generate plan documentation with all items completed."""
    plan_items = [
        {
            "item_number": 1,
            "title": "Database Setup",
            "goal": "Configure PostgreSQL database",
            "files": [
                {"path": "src/database/config.js", "action": "create", "purpose": "DB config"}
            ],
            "dependencies": "None",
            "validation": "Connection successful"
        },
        {
            "item_number": 2,
            "title": "User Model",
            "goal": "Create User model",
            "files": [
                {"path": "src/models/User.js", "action": "create", "purpose": "User entity"}
            ],
            "dependencies": "Item 1",
            "validation": "Model tests pass"
        }
    ]

    completed_items = ["Database Setup", "User Model"]

    files_to_commit = [
        {"path": "src/database/config.js", "content": ""},
        {"path": "src/models/User.js", "content": ""}
    ]

    doc = build_plan_documentation(
        project_name="User Management System",
        development_plan="Original detailed plan...",
        plan_items=plan_items,
        completed_items=completed_items,
        technical_specifications={"stack": ["Node.js", "PostgreSQL"]},
        files_to_commit=files_to_commit
    )

    # Verify completion status
    assert "✅ COMPLETED" in doc
    assert "100%" in doc
    assert "ITEM 1: Database Setup" in doc
    assert "ITEM 2: User Model" in doc

    print("\n" + "="*50)
    print("Generated DEVELOPMENT_PLAN.md:")
    print("="*50)
    print(doc[:1000])  # Print first 1000 chars
```

## Email Templates

### Example 4: Testing Start Email

```python
from app.email_templates import build_start_email

def test_project_kickoff_email():
    """Generate kickoff email for project start."""
    plan_items = [
        {"title": "Initialize Project", "description": "Setup Node.js project"},
        {"title": "Create Database", "description": "Setup MongoDB"},
        {"title": "Build API", "description": "Create REST endpoints"},
        {"title": "Add Authentication", "description": "JWT auth"},
        {"title": "Deploy", "description": "Docker deployment"}
    ]

    email = build_start_email(
        project_name="E-commerce API",
        plan_items=plan_items,
        time_estimate="6-8 hours"
    )

    # Verify email structure
    assert "subject" in email
    assert "text_body" in email
    assert "html_body" in email

    # Check content
    assert "E-commerce API" in email["subject"]
    assert "6-8 hours" in email["text_body"]
    assert all(item["title"] in email["html_body"] for item in plan_items[:5])

    print("\n" + "="*50)
    print("Email Subject:", email["subject"])
    print("="*50)
    print("\nText Body Preview:")
    print(email["text_body"][:500])
    print("\n[...HTML body omitted for brevity...]")
```

### Example 5: Testing Success Email

```python
from app.email_templates import build_success_email

def test_completion_email_with_pr():
    """Generate completion email with pull request."""
    email = build_success_email(
        project_name="E-commerce API",
        files_count=25,
        commit_sha="abc123def456",
        repo_url="https://github.com/myorg/ecommerce-api",
        branch_name="feature/api-implementation",
        pr_url="https://github.com/myorg/ecommerce-api/pull/42",
        pr_number="42"
    )

    # Verify PR information included
    assert "#42" in email["text_body"] or "42" in email["text_body"]
    assert "pull/42" in email["html_body"]
    assert "25" in email["html_body"]  # files count
    assert "abc123def456" in email["text_body"]

    print("\n" + "="*50)
    print("Success Email Generated")
    print("="*50)
    print(f"Subject: {email['subject']}")
    print(f"\nFiles Generated: 25")
    print(f"PR: #{42}")
    print(f"Commit: abc123def456")
```

## Prompt Builders

### Example 6: Testing Composer Prompt

```python
from app.prompts.composer_prompt import build_composer_prompt

def test_composer_prompt_generation():
    """Generate composer prompt with context."""
    prompt = build_composer_prompt(
        project_name="Task Manager API",
        project_description="A RESTful API for managing tasks and projects",
        technical_specifications={
            "stack": ["Python", "FastAPI", "PostgreSQL", "Docker"],
            "features": ["CRUD operations", "User auth", "Task assignments"]
        },
        qdrant_chunks=[
            {"content": "Users should be able to create and assign tasks"},
            {"content": "Support filtering tasks by status and priority"}
        ],
        jira_tasks=[
            {
                "key": "TASK-1",
                "summary": "Implement task CRUD",
                "description": "Create endpoints for task management"
            }
        ]
    )

    # Verify prompt structure
    assert len(prompt) > 1000  # Substantial prompt
    assert "Task Manager API" in prompt
    assert "Python" in prompt
    assert "FastAPI" in prompt
    assert "## 3. EXECUTABLE ITEMS" in prompt  # Critical format
    assert "Dockerfile" in prompt  # Last item requirement
    assert "README.md" in prompt

    print("\n" + "="*50)
    print(f"Composer Prompt Generated ({len(prompt)} chars)")
    print("="*50)
    print("\nPrompt Preview (first 500 chars):")
    print(prompt[:500])
    print("\n[...rest of prompt omitted...]")
```

## Graph Utilities

### Example 7: Testing Bucket/Project ID Conversion

```python
from app.services.graph.graph_utils import _bucket_from_project, _infer_project_id_from_bucket

def test_bucket_project_conversion():
    """Test conversion between project IDs and bucket names."""
    # Project ID to bucket
    project_id = "abc-123-def-456"
    bucket_name = _bucket_from_project(project_id)

    assert bucket_name == "proj-abc-123-def-456"
    print(f"\nProject ID: {project_id}")
    print(f"Bucket Name: {bucket_name}")

    # Bucket to project ID
    inferred_id = _infer_project_id_from_bucket(bucket_name)

    assert inferred_id == project_id
    print(f"Inferred ID: {inferred_id}")
    print("✅ Round-trip conversion successful")
```

### Example 8: Testing Snapshot Building

```python
from app.services.graph.graph_utils import _build_snapshot_from_files

def test_workspace_snapshot():
    """Create a workspace snapshot from files."""
    files = [
        {"path": "src/app.js", "content": "const express = require('express');"},
        {"path": "src/routes/index.js", "content": "module.exports = router;"},
        {"path": "package.json", "content": '{"name": "test"}'},
        {"path": "README.md", "content": "# Test App"}
    ]

    snapshot = _build_snapshot_from_files(files)

    # Verify snapshot structure
    assert "files" in snapshot
    assert len(snapshot["files"]) == 4

    # All files included
    paths = [f["path"] for f in snapshot["files"]]
    assert "src/app.js" in paths
    assert "package.json" in paths

    print("\n" + "="*50)
    print("Workspace Snapshot Created")
    print("="*50)
    print(f"Total Files: {len(snapshot['files'])}")
    print("\nFiles in snapshot:")
    for file_info in snapshot["files"]:
        print(f"  - {file_info['path']}")
```

## Integration Tests

### Example 9: Complete Documentation Workflow

```python
import pytest
from app.documentation_builders import build_code_documentation, build_plan_documentation

@pytest.mark.integration
def test_full_documentation_workflow(tmp_path):
    """Test complete documentation generation workflow."""
    # Simulate a real project
    project_files = [
        {"path": "package.json", "content": '{"name": "blog-api", "version": "1.0.0"}'},
        {"path": "src/models/Post.js", "content": "class Post { /* ... */ }"},
        {"path": "src/models/User.js", "content": "class User { /* ... */ }"},
        {"path": "src/controllers/PostController.js", "content": "exports.create = ..."},
        {"path": "src/routes/posts.js", "content": "router.post('/api/posts', ...)"},
        {"path": "Dockerfile", "content": "FROM node:18\n..."},
        {"path": "README.md", "content": "# Blog API"}
    ]

    # Generate code documentation
    code_docs = build_code_documentation(
        workspace_dir=str(tmp_path),
        project_name="Blog API",
        technical_specifications={"stack": ["Node.js", "Express", "MongoDB"]},
        files_to_commit=project_files
    )

    # Assertions for code docs
    assert len(code_docs) >= 2
    assert "Blog API" in code_docs["PROJECT_OVERVIEW.md"]

    # Generate plan documentation
    plan_doc = build_plan_documentation(
        project_name="Blog API",
        development_plan="Detailed plan...",
        plan_items=[
            {
                "item_number": 1,
                "title": "Setup",
                "goal": "Initialize project",
                "files": [{"path": "package.json", "action": "create", "purpose": "Config"}],
                "validation": "npm install works"
            }
        ],
        completed_items=["Setup"],
        technical_specifications={"stack": ["Node.js"]},
        files_to_commit=project_files
    )

    # Assertions for plan docs
    assert "✅" in plan_doc

    # Summary
    print("\n" + "="*60)
    print("FULL DOCUMENTATION WORKFLOW COMPLETED")
    print("="*60)
    print(f"\nGenerated Documents:")
    for doc_name in code_docs.keys():
        print(f"  ✅ {doc_name}")
    print(f"  ✅ DEVELOPMENT_PLAN.md")
    print(f"\nTotal Documentation Files: {len(code_docs) + 1}")
```

## Running the Examples

### Run Individual Examples

```bash
# Copy an example to a test file
# Example: Copy Example 1 to a new file

cat > test_example.py << 'EOF'
from app.documentation_builders import build_code_documentation

def test_simple_project_documentation():
    # ... (paste example code here)
    pass
EOF

# Run it
pytest test_example.py -v -s
```

### Interactive Testing

```python
# Start Python interpreter
python

# Import and run
from app.documentation_builders import build_code_documentation

files = [{"path": "test.js", "content": "console.log('test');"}]
docs = build_code_documentation("/tmp", "Test", {}, files)
print(docs["PROJECT_OVERVIEW.md"])
```

## Tips for Writing Your Own Tests

1. **Start Simple**: Begin with basic inputs and outputs
2. **Use Fixtures**: Leverage conftest.py fixtures for common data
3. **Test Edge Cases**: Empty inputs, large inputs, special characters
4. **Verify Structure**: Check that all expected fields/keys are present
5. **Check Content**: Verify the actual values, not just presence
6. **Print Output**: Use `-s` flag to see print statements during development

---

Happy Testing! 🧪
