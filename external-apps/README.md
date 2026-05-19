# External Apps (MCP Clients)

This directory hosts tooling that communicates with the MCP server (VS Code extensions, IDE helpers, automation scripts). Each tool should:

- Authenticate against `mcp-server` using its assigned token.
- Declare the MCP tools it requires (e.g., `submit_task`, `get_context`).
- Handle streaming responses and error payloads gracefully.

Add client-specific documentation and source code here as the integrations mature.
