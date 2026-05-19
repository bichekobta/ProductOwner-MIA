# ============================================================================
# MCP Proxy Dockerfile
# Purpose: Bridge between HTTP and stdio-based MCP servers
# ============================================================================

FROM python:3.11-slim

# Install GitHub MCP Server binary
# Note: We're using multi-stage build pattern to get the binary from the official image
FROM ghcr.io/github/github-mcp-server:latest AS github-mcp
# Extract the binary

FROM python:3.11-slim

WORKDIR /app

# Copy GitHub MCP Server binary from official image
COPY --from=github-mcp /server/github-mcp-server /server/github-mcp-server
RUN chmod +x /server/github-mcp-server

# Install Python dependencies
COPY services/core/api-layer/mcp-proxy/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY services/core/api-layer/mcp-proxy/app ./app

# Expose port
EXPOSE 8002

# Health check
HEALTHCHECK --interval=15s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import http.client; conn = http.client.HTTPConnection('localhost', 8002, timeout=2); conn.request('GET', '/health'); exit(0 if conn.getresponse().status == 200 else 1)"

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]

