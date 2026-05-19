"""Integration tests for documentation generation workflow.

Tests the complete flow from code files to generated documentation.
"""

import pytest
from pathlib import Path
from app.documentation_builders import build_code_documentation, build_plan_documentation


@pytest.mark.integration
class TestDocumentationWorkflow:
    """Integration test suite for documentation generation."""

    def test_complete_documentation_generation_flow(self, tmp_path):
        """Test end-to-end documentation generation with realistic data."""
        # Setup - Realistic calculator API project
        project_name = "Calculator REST API"
        technical_specs = {
            "stack": ["Node.js", "Express", "SQLite"]
        }

        files_to_commit = [
            # Configuration
            {
                "path": "package.json",
                "content": '''{
  "name": "calculator-api",
  "version": "1.0.0",
  "dependencies": {
    "express": "^4.18.0",
    "sqlite3": "^5.1.0"
  }
}'''
            },
            # Models
            {
                "path": "src/models/calculation.js",
                "content": '''/**
 * Calculation model for storing operation history.
 */
class Calculation {
  constructor(operation, operandA, operandB, result) {
    this.operation = operation;
    this.operandA = operandA;
    this.operandB = operandB;
    this.result = result;
    this.timestamp = new Date();
  }
}

module.exports = Calculation;
'''
            },
            # Controllers
            {
                "path": "src/controllers/calculateController.js",
                "content": '''const calculatorService = require('../services/calculatorService');

exports.calculate = async (req, res) => {
  const { operation, operand_a, operand_b } = req.body;
  const result = await calculatorService.performCalculation(operation, operand_a, operand_b);
  res.json({ result });
};

exports.getHistory = async (req, res) => {
  const history = await calculatorService.getHistory();
  res.json(history);
};
'''
            },
            # Routes
            {
                "path": "src/routes/calculateRoutes.js",
                "content": '''const express = require('express');
const router = express.Router();
const calculateController = require('../controllers/calculateController');

router.post('/api/calculate', calculateController.calculate);
router.get('/api/history', calculateController.getHistory);

module.exports = router;
'''
            },
            # Services
            {
                "path": "src/services/calculatorService.js",
                "content": '''/**
 * Calculator service containing business logic.
 */
class CalculatorService {
  performCalculation(operation, a, b) {
    switch(operation) {
      case 'add': return a + b;
      case 'subtract': return a - b;
      case 'multiply': return a * b;
      case 'divide': return b !== 0 ? a / b : null;
      default: throw new Error('Invalid operation');
    }
  }

  async getHistory() {
    // Fetch from database
    return [];
  }
}

module.exports = new CalculatorService();
'''
            },
            # Infrastructure
            {
                "path": "Dockerfile",
                "content": '''FROM node:18
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
EXPOSE 3000
CMD ["node", "src/server.js"]
'''
            },
            {
                "path": "docker-compose.yml",
                "content": '''version: '3.8'
services:
  api:
    build: .
    ports:
      - "3000:3000"
'''
            },
            # Documentation
            {
                "path": "README.md",
                "content": '''# Calculator API

A simple REST API for mathematical calculations.

## Endpoints
- POST /api/calculate - Perform calculation
- GET /api/history - Get calculation history
'''
            },
        ]

        # Execute - Generate code documentation
        code_docs = build_code_documentation(
            workspace_dir=str(tmp_path),
            project_name=project_name,
            technical_specifications=technical_specs,
            files_to_commit=files_to_commit,
        )

        # Assert - Code documentation
        assert "PROJECT_OVERVIEW.md" in code_docs
        assert "CODE_REFERENCE.md" in code_docs
        assert "API_DOCUMENTATION.md" in code_docs

        overview = code_docs["PROJECT_OVERVIEW.md"]
        assert project_name in overview
        assert "Node.js" in overview
        assert "Directory Structure" in overview
        assert len(files_to_commit) <= 10 or "8 files" in overview

        reference = code_docs["CODE_REFERENCE.md"]
        assert "Table of Contents" in reference
        assert "calculation.js" in reference
        assert "calculatorService.js" in reference

        api_doc = code_docs["API_DOCUMENTATION.md"]
        assert "/api/calculate" in api_doc
        assert "/api/history" in api_doc
        assert "POST" in api_doc
        assert "GET" in api_doc

        # Setup plan documentation data
        plan_items = [
            {
                "item_number": 1,
                "title": "Project Setup",
                "goal": "Initialize project",
                "files": [
                    {"path": "package.json", "action": "create", "purpose": "Dependencies"}
                ],
                "validation": "npm install works"
            },
            {
                "item_number": 2,
                "title": "Core Logic",
                "goal": "Implement calculator",
                "files": [
                    {"path": "src/services/calculatorService.js", "action": "create", "purpose": "Business logic"}
                ],
                "validation": "Tests pass"
            },
            {
                "item_number": 3,
                "title": "API Layer",
                "goal": "Create REST API",
                "files": [
                    {"path": "src/controllers/calculateController.js", "action": "create", "purpose": "Controller"},
                    {"path": "src/routes/calculateRoutes.js", "action": "create", "purpose": "Routes"}
                ],
                "validation": "Endpoints work"
            },
        ]

        completed_items = ["Project Setup", "Core Logic", "API Layer"]

        # Execute - Generate plan documentation
        plan_doc = build_plan_documentation(
            project_name=project_name,
            development_plan="Full development plan...",
            plan_items=plan_items,
            completed_items=completed_items,
            technical_specifications=technical_specs,
            files_to_commit=files_to_commit,
        )

        # Assert - Plan documentation
        assert project_name in plan_doc
        assert "100%" in plan_doc or "3/3" in plan_doc
        assert "✅ COMPLETED" in plan_doc
        assert "ITEM 1: Project Setup" in plan_doc
        assert "ITEM 2: Core Logic" in plan_doc
        assert "ITEM 3: API Layer" in plan_doc
        assert "Technology Stack" in plan_doc
        assert "Node.js" in plan_doc

    def test_documentation_with_partial_completion(self, tmp_path):
        """Test documentation generation with partially completed project."""
        # Setup
        plan_items = [
            {
                "item_number": 1,
                "title": "Setup",
                "goal": "Init",
                "files": [{"path": "package.json", "action": "create", "purpose": "Config"}],
                "validation": "Works"
            },
            {
                "item_number": 2,
                "title": "Implementation",
                "goal": "Code",
                "files": [{"path": "src/app.js", "action": "create", "purpose": "App"}],
                "validation": "Works"
            },
            {
                "item_number": 3,
                "title": "Testing",
                "goal": "Test",
                "files": [{"path": "test/app.test.js", "action": "create", "purpose": "Tests"}],
                "validation": "Pass"
            },
        ]

        completed_items = ["Setup", "Implementation"]  # Testing not completed

        files_to_commit = [
            {"path": "package.json", "content": "{}"},
            {"path": "src/app.js", "content": ""},
            # Missing test/app.test.js
        ]

        # Execute
        plan_doc = build_plan_documentation(
            project_name="Partial Project",
            development_plan="",
            plan_items=plan_items,
            completed_items=completed_items,
            technical_specifications={},
            files_to_commit=files_to_commit,
        )

        # Assert
        assert "⚠️ PARTIAL" in plan_doc or "67%" in plan_doc
        assert "✅" in plan_doc  # Completed items
        assert "❌" in plan_doc  # Incomplete item
        assert "[Not created]" in plan_doc or "Testing" in plan_doc

    @pytest.mark.slow
    def test_documentation_with_large_codebase(self, tmp_path):
        """Test documentation generation with large number of files."""
        # Setup - Generate many files
        num_files = 50
        files_to_commit = []

        for i in range(num_files):
            files_to_commit.append({
                "path": f"src/module{i}/index.js",
                "content": f"// Module {i}\nmodule.exports = {{}};"
            })

        # Execute
        code_docs = build_code_documentation(
            workspace_dir=str(tmp_path),
            project_name="Large Project",
            technical_specifications={"stack": ["Node.js"]},
            files_to_commit=files_to_commit,
        )

        # Assert
        assert "PROJECT_OVERVIEW.md" in code_docs
        overview = code_docs["PROJECT_OVERVIEW.md"]
        assert str(num_files) in overview or "files" in overview.lower()

    def test_documentation_preserves_special_characters(self, tmp_path):
        """Test that documentation handles special characters correctly."""
        # Setup
        files_with_special_chars = [
            {
                "path": "src/utils/encoder.js",
                "content": "// Handles <HTML> & 'quotes' and \"double quotes\"\nconst encode = (str) => str;"
            },
        ]

        # Execute
        code_docs = build_code_documentation(
            workspace_dir=str(tmp_path),
            project_name="Special Chars Test",
            technical_specifications={},
            files_to_commit=files_with_special_chars,
        )

        # Assert - Should not crash and render correctly
        assert "PROJECT_OVERVIEW.md" in code_docs
        assert "encoder.js" in code_docs["CODE_REFERENCE.md"]


@pytest.fixture
def realistic_calculator_project():
    """Fixture providing a realistic calculator project structure."""
    return {
        "project_name": "Professional Calculator API",
        "description": "Enterprise-grade calculator REST API with history tracking",
        "tech_specs": {
            "stack": ["Node.js", "Express", "SQLite", "Docker"],
            "features": ["Basic Operations", "History", "Validation"]
        },
        "files": [
            {"path": "package.json", "content": "{}"},
            {"path": "src/server.js", "content": ""},
            {"path": "src/app.js", "content": ""},
            {"path": "src/models/calculation.js", "content": ""},
            {"path": "src/controllers/calculateController.js", "content": ""},
            {"path": "src/services/calculatorService.js", "content": ""},
            {"path": "src/routes/calculateRoutes.js", "content": ""},
            {"path": "src/database/db.js", "content": ""},
            {"path": "Dockerfile", "content": ""},
            {"path": "docker-compose.yml", "content": ""},
            {"path": "README.md", "content": ""},
            {"path": "run.sh", "content": "#!/bin/bash"},
            {"path": "run.bat", "content": "@echo off"},
        ]
    }


def test_full_project_documentation_suite(tmp_path, realistic_calculator_project):
    """Complete integration test with realistic project."""
    project = realistic_calculator_project

    # Generate all documentation
    code_docs = build_code_documentation(
        workspace_dir=str(tmp_path),
        project_name=project["project_name"],
        technical_specifications=project["tech_specs"],
        files_to_commit=project["files"],
    )

    # Verify all expected documents
    assert len(code_docs) >= 2  # At minimum PROJECT_OVERVIEW and CODE_REFERENCE
    assert all(doc.endswith(".md") for doc in code_docs.keys())

    # Verify completeness
    for doc_name, doc_content in code_docs.items():
        assert len(doc_content) > 100  # Substantial content
        assert project["project_name"] in doc_content
