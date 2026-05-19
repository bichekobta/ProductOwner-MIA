"""Integration tests comparing old (main.py) vs new (main_new.py) implementations.

These tests ensure 100% API compatibility between versions.
"""

import pytest


class TestHealthEndpoints:
    """Test health check endpoints for compatibility."""
    
    def test_healthz_compatibility(self, old_client, new_client):
        """Test that /healthz returns compatible responses."""
        old_response = old_client.get("/healthz")
        new_response = new_client.get("/healthz")
        
        # Both should return 200
        assert old_response.status_code == 200
        assert new_response.status_code == 200
        
        old_data = old_response.json()
        new_data = new_response.json()
        
        # Both should have status=ok
        assert old_data["status"] == "ok"
        assert new_data["status"] == "ok"
        
        # Both should have server key
        assert "server" in old_data
        assert "server" in new_data
    
    def test_health_compatibility(self, old_client, new_client):
        """Test that /health returns compatible responses."""
        old_response = old_client.get("/health")
        new_response = new_client.get("/health")
        
        assert old_response.status_code == 200
        assert new_response.status_code == 200
        
        old_data = old_response.json()
        new_data = new_response.json()
        
        # Both should be healthy
        assert old_data["status"] in ["healthy", "ok"]
        assert new_data["status"] in ["healthy", "ok"]
        
        # Both should have services info
        assert "services" in old_data
        assert "services" in new_data
        
        # Both should report read_only_mode
        assert "read_only_mode" in old_data
        assert "read_only_mode" in new_data


class TestToolListing:
    """Test tool listing endpoint for compatibility."""
    
    def test_list_tools_endpoint_exists(self, old_client, new_client):
        """Test that /mcp/tools endpoint exists in both versions."""
        old_response = old_client.get("/mcp/tools")
        new_response = new_client.get("/mcp/tools")
        
        assert old_response.status_code == 200
        assert new_response.status_code == 200
    
    def test_list_tools_response_structure(self, old_client, new_client):
        """Test that tools response has same structure."""
        old_response = old_client.get("/mcp/tools")
        new_response = new_client.get("/mcp/tools")
        
        old_data = old_response.json()
        new_data = new_response.json()
        
        # Both should have "tools" key
        assert "tools" in old_data
        assert "tools" in new_data
        
        # Both should be lists
        assert isinstance(old_data["tools"], list)
        assert isinstance(new_data["tools"], list)
    
    def test_tool_count_identical(self, old_client, new_client):
        """Test that both versions return same number of tools."""
        old_response = old_client.get("/mcp/tools")
        new_response = new_client.get("/mcp/tools")
        
        old_tools = old_response.json()["tools"]
        new_tools = new_response.json()["tools"]
        
        assert len(old_tools) == len(new_tools), \
            f"Tool count mismatch: old={len(old_tools)}, new={len(new_tools)}"
    
    def test_tool_names_identical(self, old_client, new_client):
        """Test that both versions have same tool names."""
        old_response = old_client.get("/mcp/tools")
        new_response = new_client.get("/mcp/tools")
        
        old_tools = old_response.json()["tools"]
        new_tools = new_response.json()["tools"]
        
        old_names = sorted([t["name"] for t in old_tools])
        new_names = sorted([t["name"] for t in new_tools])
        
        assert old_names == new_names, \
            f"Tool names mismatch.\nOld: {old_names}\nNew: {new_names}"
    
    def test_tool_structure_identical(self, old_client, new_client):
        """Test that tool objects have same structure."""
        old_response = old_client.get("/mcp/tools")
        new_response = new_client.get("/mcp/tools")
        
        old_tools = old_response.json()["tools"]
        new_tools = new_response.json()["tools"]
        
        if old_tools and new_tools:
            old_tool = old_tools[0]
            new_tool = new_tools[0]
            
            # Same keys
            assert set(old_tool.keys()) == set(new_tool.keys())
            
            # Required fields present
            assert "name" in old_tool
            assert "description" in old_tool
            assert "parameters" in old_tool


class TestToolExecution:
    """Test tool execution endpoint for compatibility."""
    
    def test_execute_tool_endpoint_exists(self, old_client, new_client):
        """Test that /mcp/tools/call endpoint exists."""
        # Using get_server_info which should always exist
        payload = {
            "name": "get_server_info",
            "arguments": {}
        }
        
        old_response = old_client.post("/mcp/tools/call", json=payload)
        new_response = new_client.post("/mcp/tools/call", json=payload)
        
        assert old_response.status_code == 200
        assert new_response.status_code == 200
    
    def test_execute_tool_response_structure(self, old_client, new_client):
        """Test that tool execution response has same structure."""
        payload = {
            "name": "get_server_info",
            "arguments": {}
        }
        
        old_response = old_client.post("/mcp/tools/call", json=payload)
        new_response = new_client.post("/mcp/tools/call", json=payload)
        
        old_data = old_response.json()
        new_data = new_response.json()
        
        # Required fields
        assert "success" in old_data
        assert "success" in new_data
        assert "result" in old_data
        assert "result" in new_data
        assert "error" in old_data
        assert "error" in new_data
    
    def test_execute_nonexistent_tool_compatibility(self, old_client, new_client):
        """Test that both versions handle non-existent tool identically."""
        payload = {
            "name": "nonexistent_tool_12345",
            "arguments": {}
        }
        
        old_response = old_client.post("/mcp/tools/call", json=payload)
        new_response = new_client.post("/mcp/tools/call", json=payload)
        
        # Both should indicate failure
        old_data = old_response.json()
        new_data = new_response.json()
        
        # If old returns 200 with success=false
        if old_response.status_code == 200:
            assert old_data["success"] is False
            assert new_response.status_code == 200
            assert new_data["success"] is False
        # If old returns 404
        elif old_response.status_code == 404:
            assert new_response.status_code == 404


class TestLegacyEndpoints:
    """Test legacy endpoint compatibility."""
    
    def test_legacy_get_tool_info(self, old_client, new_client):
        """Test legacy GET /mcp/tools/atlassian/{tool_name}."""
        old_response = old_client.get("/mcp/tools/atlassian/test_tool")
        new_response = new_client.get("/mcp/tools/atlassian/test_tool")
        
        # Should return same structure
        old_data = old_response.json()
        new_data = new_response.json()
        
        assert "tool_name" in old_data
        assert "tool_name" in new_data
        assert old_data["tool_name"] == new_data["tool_name"]
    
    def test_legacy_post_tool_execution(self, old_client, new_client):
        """Test legacy POST /mcp/tools/atlassian/{tool_name}."""
        payload = {"arguments": {}}
        
        old_response = old_client.post(
            "/mcp/tools/atlassian/get_server_info",
            json=payload
        )
        new_response = new_client.post(
            "/mcp/tools/atlassian/get_server_info",
            json=payload
        )
        
        # Both should work
        assert old_response.status_code == 200
        assert new_response.status_code == 200
        
        old_data = old_response.json()
        new_data = new_response.json()
        
        # Should have same response structure
        assert "success" in old_data
        assert "success" in new_data


class TestResponseCompatibility:
    """Test detailed response compatibility."""
    
    @pytest.mark.parametrize("endpoint", [
        "/healthz",
        "/health",
        "/mcp/tools",
    ])
    def test_response_json_serializable(self, old_client, new_client, endpoint):
        """Test that responses are valid JSON."""
        old_response = old_client.get(endpoint)
        new_response = new_client.get(endpoint)
        
        # Should not raise
        old_data = old_response.json()
        new_data = new_response.json()
        
        assert isinstance(old_data, (dict, list))
        assert isinstance(new_data, (dict, list))
    
    def test_content_type_compatibility(self, old_client, new_client):
        """Test that Content-Type headers match."""
        old_response = old_client.get("/mcp/tools")
        new_response = new_client.get("/mcp/tools")
        
        assert "application/json" in old_response.headers.get("content-type", "")
        assert "application/json" in new_response.headers.get("content-type", "")


