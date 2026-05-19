"""Unit tests for graph utility functions.

Tests helper functions used across the developer graph workflow.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from app.services.graph.graph_utils import (
    _bucket_from_project,
    _infer_project_id_from_bucket,
    _build_snapshot_from_files,
)


class TestGraphUtils:
    """Test suite for graph utility functions."""

    def test_bucket_from_project_valid_id(self):
        """Test bucket name generation from project ID."""
        # Execute
        result = _bucket_from_project("abc-123-def-456")

        # Assert
        assert isinstance(result, str)
        assert result == "proj-abc-123-def-456"

    def test_bucket_from_project_none(self):
        """Test bucket generation with None project ID."""
        # Execute
        result = _bucket_from_project(None)

        # Assert
        assert result is None

    def test_bucket_from_project_empty_string(self):
        """Test bucket generation with empty string."""
        # Execute
        result = _bucket_from_project("")

        # Assert
        assert result is None or result == ""

    def test_infer_project_id_from_bucket_valid(self):
        """Test project ID inference from bucket name."""
        # Execute
        result = _infer_project_id_from_bucket("proj-abc-123-def-456")

        # Assert
        assert result == "abc-123-def-456"

    def test_infer_project_id_from_bucket_invalid(self):
        """Test project ID inference from invalid bucket."""
        # Execute
        result = _infer_project_id_from_bucket("invalid-bucket-name")

        # Assert
        assert result is None or result == "invalid-bucket-name"

    def test_infer_project_id_from_bucket_none(self):
        """Test project ID inference with None."""
        # Execute
        result = _infer_project_id_from_bucket(None)

        # Assert
        assert result is None

    def test_build_snapshot_from_files_basic(self):
        """Test snapshot building from file list."""
        # Setup
        files = [
            {"path": "src/index.js", "content": "const app = express();"},
            {"path": "package.json", "content": '{"name": "test"}'},
        ]

        # Execute
        result = _build_snapshot_from_files(files)

        # Assert
        assert isinstance(result, dict)
        assert "tree" in result
        assert "stats" in result
        assert "sampled_files" in result
        assert result["stats"]["total_files"] == 2
        assert any(f["path"] == "src/index.js" for f in result["sampled_files"])

    def test_build_snapshot_from_files_empty(self):
        """Test snapshot building with empty file list."""
        # Execute
        result = _build_snapshot_from_files([])

        # Assert
        assert isinstance(result, dict)
        assert "tree" in result
        assert "stats" in result
        assert "sampled_files" in result
        assert result["stats"]["total_files"] == 0
        assert len(result["sampled_files"]) == 0

    def test_build_snapshot_includes_metadata(self):
        """Test that snapshot includes metadata."""
        # Setup
        files = [
            {"path": "test.js", "content": "console.log('test');"},
        ]

        # Execute
        result = _build_snapshot_from_files(files)

        # Assert
        assert "stats" in result
        assert "generated_at" in result["stats"]
        assert "total_files" in result["stats"]
        assert result["stats"]["total_files"] == 1

    def test_build_snapshot_large_files(self):
        """Test snapshot with large files."""
        # Setup - Create a large file
        large_content = "x" * 1000000  # 1MB
        files = [
            {"path": "large.txt", "content": large_content},
        ]

        # Execute
        result = _build_snapshot_from_files(files)

        # Assert
        assert isinstance(result, dict)
        assert "stats" in result
        assert result["stats"]["total_files"] == 1
        # Large files should not be in sampled_files (max_bytes default is 8192)
        assert len(result["sampled_files"]) == 0

    def test_build_snapshot_preserves_paths(self):
        """Test that file paths are preserved in snapshot."""
        # Setup
        files = [
            {"path": "src/models/user.js", "content": ""},
            {"path": "src/controllers/auth.js", "content": ""},
            {"path": "config/database.js", "content": ""},
        ]

        # Execute
        result = _build_snapshot_from_files(files)

        # Assert
        paths = [f["path"] for f in result["sampled_files"]]
        assert "src/models/user.js" in paths
        assert "src/controllers/auth.js" in paths
        assert "config/database.js" in paths
        assert result["stats"]["total_files"] == 3


class TestGraphUtilsWithMocks:
    """Test suite for graph utils with mocked dependencies."""

    @patch('app.services.graph.graph_utils.Path')
    def test_cleanup_workspace_success(self, mock_path):
        """Test successful workspace cleanup."""
        # This test would require importing _cleanup_workspace_dir
        # which may be a private function
        # Placeholder for demonstration
        pass

    def test_upload_workspace_artifacts_success(self):
        """Test placeholder - MinIO client not in graph_utils."""
        # MinIO functionality is in separate modules
        # This test is a placeholder for future integration tests
        pass


@pytest.fixture
def sample_files_for_snapshot():
    """Provide sample files for snapshot testing."""
    return [
        {
            "path": "src/app.js",
            "content": "const express = require('express');"
        },
        {
            "path": "src/routes/index.js",
            "content": "module.exports = router;"
        },
        {
            "path": "package.json",
            "content": '{"name": "test-app"}'
        },
        {
            "path": "README.md",
            "content": "# Test Application"
        },
    ]


def test_snapshot_workflow(sample_files_for_snapshot):
    """Integration test for snapshot creation workflow."""
    # Execute
    snapshot = _build_snapshot_from_files(sample_files_for_snapshot)

    # Assert complete workflow
    assert snapshot is not None
    assert "tree" in snapshot
    assert "stats" in snapshot
    assert "sampled_files" in snapshot
    assert snapshot["stats"]["total_files"] == 4

    # Verify all files included in sampled_files
    snapshot_paths = [f["path"] for f in snapshot["sampled_files"]]
    for original_file in sample_files_for_snapshot:
        assert original_file["path"] in snapshot_paths
