# 🎯 IA-Factory Orchestrator

## 📋 Overview

The **Orchestrator** is the central coordination service of the IA-Factory ecosystem. It consolidates configuration management, context aggregation, and agent coordination into a single robust and scalable service.

### Key Features

- **🔧 Configuration Management**: Load and manage agent configs from JSON files
- **🔄 Context Aggregation**: Coordinate with data services (vector + storage) for complete context
- **🤖 Agent Coordination**: Dispatch tasks to appropriate AI agents with configuration and context
- **🛠️ MCP Integration**: Proxy for external tools through MCP Hub
- **📊 Health Monitoring**: Comprehensive status monitoring of all components
- **🔍 Structured Logging**: Complete traceability of operations and errors

### Architecture

```
┌─────────────────────────────────────────────────────────┐
│              IA-Factory Orchestrator                    │
├─────────────────────────────────────────────────────────┤
│  Configuration  │  Context       │  Agent              │
│  Manager        │  Aggregator    │  Client             │
│                 │                │                     │
│  • Load configs │  • Vector data │  • Dispatch         │
│  • Settings     │  • Chat history│  • Health           │
│  • Fallbacks    │  • Structured  │  • Routing          │
├─────────────────────────────────────────────────────────┤
│           FastAPI REST API                              │
│  Config  │  Context  │  Dispatch  │  MCP  │  Health    │
└─────────────────────────────────────────────────────────┘
```

---

## 🔧 Configuration

### Environment Variables

| Variable              | Description         | Default                       | Required |
| --------------------- | ------------------- | ----------------------------- | -------- |
| `VECTOR_SERVICE_URL`  | Vector service URL  | `http://vector-service:8205`  | Yes      |
| `STORAGE_SERVICE_URL` | Storage service URL | `http://storage-service:8206` | Yes      |
| `MCP_HUB_URL`         | MCP Hub URL         | `http://mcp-hub:8001`         | Yes      |
| `CONFIG_ROOT`         | Config directory    | `/app/config`                 | Yes      |
| `DEFAULT_CONFIG_FILE` | Default config file | `agents.json`                 | No       |
| `LOG_LEVEL`           | Logging level       | `INFO`                        | No       |

---

## 📝 API Endpoints

### Health & Monitoring

| Endpoint   | Method | Description                       |
| ---------- | ------ | --------------------------------- |
| `/healthz` | GET    | Comprehensive orchestrator status |

### Task Dispatch

| Endpoint       | Method | Description            |
| -------------- | ------ | ---------------------- |
| `/v1/dispatch` | POST   | Dispatch task to agent |

### Configuration Management

| Endpoint             | Method | Description                   |
| -------------------- | ------ | ----------------------------- |
| `/v1/config`         | GET    | List all agent configurations |
| `/v1/config/{agent}` | GET    | Get specific agent config     |
| `/v1/config/files`   | GET    | List available config files   |
| `/v1/config/reload`  | POST   | Reload config from disk       |

### Context Management

| Endpoint                | Method | Description            |
| ----------------------- | ------ | ---------------------- |
| `/v1/context/{task_id}` | GET    | Get context for task   |
| `/v1/context/{task_id}` | POST   | Store context for task |

### MCP Tool Integration

| Endpoint        | Method | Description              |
| --------------- | ------ | ------------------------ |
| `/v1/mcp/tools` | GET    | List available MCP tools |
| `/v1/mcp/tools` | POST   | Execute MCP tool         |

---

## 🚀 Quick Start

### Health Check

```bash
curl http://localhost:8100/healthz | jq .
```

### Dispatch Task

```bash
curl -X POST http://localhost:8100/v1/dispatch \
  -H "Content-Type: application/json" \
  -d '{
    "task_type": "development",
    "payload": {
      "description": "Implement user authentication",
      "requirements": ["JWT tokens", "Password hashing"]
    },
    "correlation_id": "task-001"
  }'
```

### Get Configuration

```bash
# List all configurations
curl http://localhost:8100/v1/config | jq .

# Get specific agent config
curl http://localhost:8100/v1/config/developer | jq .

# Reload configuration
curl -X POST http://localhost:8100/v1/config/reload
```

### MCP Tools

```bash
# List available tools
curl http://localhost:8100/v1/mcp/tools | jq .

# Execute tool
curl -X POST http://localhost:8100/v1/mcp/tools \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "atlassian",
    "tool_name": "create_jira_issue",
    "arguments": {
      "project": "PROJ",
      "summary": "New feature",
      "description": "Feature description"
    }
  }'
```

---

## 📊 Request/Response Formats

### Task Dispatch Request

```json
{
  "task_type": "development|architecture|ownership",
  "payload": {
    "description": "Task description",
    "requirements": ["req1", "req2"],
    "context": "additional context"
  },
  "correlation_id": "optional-task-id"
}
```

### Success Response

```json
{
  "task_id": "task-001",
  "status": "completed",
  "result": {
    "content": "Task output...",
    "agent_used": "developer",
    "execution_time": "15.2s"
  }
}
```

### Health Check Response

```json
{
  "status": "healthy",
  "service": "orchestrator",
  "configuration": {
    "status": "healthy",
    "agents_configured": ["owner", "architect", "developer"]
  },
  "context_aggregator": {
    "status": "healthy",
    "storage_service": "healthy",
    "vector_service": "healthy"
  },
  "agents": {
    "owner": { "status": "healthy", "agent_url": "http://owner-agent:8201" },
    "architect": {
      "status": "healthy",
      "agent_url": "http://architect-agent:8200"
    },
    "developer": {
      "status": "healthy",
      "agent_url": "http://developer-agent:8202"
    }
  }
}
```

---

## 🧪 Testing

### Basic Health Check

```bash
curl http://localhost:8100/healthz
```

**Expected**: Status 200 with comprehensive health info

### Configuration Tests

```bash
# List configurations
curl http://localhost:8100/v1/config

# Get specific agent
curl http://localhost:8100/v1/config/developer

# Reload config
curl -X POST http://localhost:8100/v1/config/reload
```

### Task Dispatch Tests

```bash
# Architecture task
curl -X POST http://localhost:8100/v1/dispatch \
  -d '{"task_type": "architecture", "payload": {"description": "Design API"}}'

# Development task
curl -X POST http://localhost:8100/v1/dispatch \
  -d '{"task_type": "development", "payload": {"description": "Create REST API"}}'

# Ownership task
curl -X POST http://localhost:8100/v1/dispatch \
  -d '{"task_type": "ownership", "payload": {"description": "Analyze docs"}}'
```

---

## 🔍 Troubleshooting

### Orchestrator Unhealthy

**Symptoms**: Health check fails or returns degraded status

**Solutions**:

```bash
# Check logs
docker logs ia-factory-orchestrator --tail 50

# Verify services connectivity
curl http://localhost:8205/healthz  # Vector service
curl http://localhost:8206/healthz  # Storage service
curl http://localhost:8001/healthz  # MCP Hub

# Check environment
docker exec ia-factory-orchestrator printenv | grep -E "(SERVICE_URL|CONFIG)"
```

### Task Dispatch Fails

**Symptoms**: 500 error or timeout on dispatch

**Solutions**:

```bash
# Check agent connectivity
curl http://localhost:8201/health  # Owner
curl http://localhost:8200/health  # Architect
curl http://localhost:8202/health  # Developer

# Verify configuration
curl http://localhost:8100/v1/config

# Check logs
docker logs ia-factory-orchestrator | grep -E "(dispatch|error)"
```

### Configuration Not Loading

**Symptoms**: Empty configuration or missing agents

**Solutions**:

```bash
# Verify config file exists
docker exec ia-factory-orchestrator ls -la /app/config/

# Check config file content
docker exec ia-factory-orchestrator cat /app/config/agents.json

# Reload configuration
curl -X POST http://localhost:8100/v1/config/reload

# Check logs
docker logs ia-factory-orchestrator | grep -E "(config|load)"
```

### MCP Tools Not Available

**Symptoms**: Empty tool list or 503 error

**Solutions**:

```bash
# Check MCP Hub
curl http://localhost:8001/healthz

# Verify MCP_HUB_URL
docker exec ia-factory-orchestrator printenv MCP_HUB_URL

# Check logs
docker logs ia-factory-orchestrator | grep mcp
```

---

## 📈 Performance Metrics

- **Health Check**: < 200ms
- **Configuration Reload**: < 500ms
- **Task Dispatch**: < 30s (depends on agent)
- **Context Aggregation**: < 1s
- **MCP Tool Execution**: < 5s (depends on tool)

---

## 🏗️ Components

### Configuration Manager

- Loads agent configs from JSON files
- Supports dynamic reload
- Validates configuration structure
- Provides agent-specific settings

### Context Aggregator

- Fetches vector data from vector-service
- Retrieves chat history from storage-service
- Combines data into structured context
- Caches frequently accessed data

### Agent Client

- HTTP client for agent communication
- Health check monitoring
- Task dispatch with retry logic
- Response validation

### MCP Integration

- Proxy for MCP Hub tools
- Tool discovery and listing
- Execution with argument validation
- Error handling and logging

---

## 🔗 Client Integration

### Python Example

```python
import httpx

class OrchestratorClient:
    def __init__(self, base_url="http://localhost:8100"):
        self.base_url = base_url

    async def dispatch_task(self, task_type, payload, correlation_id=None):
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.base_url}/v1/dispatch",
                json={
                    "task_type": task_type,
                    "payload": payload,
                    "correlation_id": correlation_id
                }
            )
            return response.json()

    async def get_config(self, agent=None):
        endpoint = f"/v1/config/{agent}" if agent else "/v1/config"
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{self.base_url}{endpoint}")
            return response.json()

# Usage
client = OrchestratorClient()
result = await client.dispatch_task(
    "development",
    {"description": "Create API endpoint"}
)
```

---

## 📊 Logging

### Log Levels

- **INFO**: Startup, configuration load, task dispatch, health checks
- **WARNING**: Service degradation, timeouts, fallbacks
- **ERROR**: Connection failures, task failures, configuration errors

### Example Logs

```
INFO:app.main:🚀 Starting IA-Factory Orchestrator...
INFO:app.main:📁 Loading configuration from /app/config/agents.json
INFO:app.main:✅ Configuration loaded: 3 agents configured
INFO:app.main:🔗 Validating service connectivity...
INFO:app.main:✅ Vector Service: healthy
INFO:app.main:✅ Storage Service: healthy
INFO:app.main:✅ MCP Hub: healthy
INFO:app.main:🎯 Orchestrator startup complete
```

---

## 📚 Additional Resources

- **Configuration File**: `/config/agents.json`
- **Architecture Docs**: `/docs/architecture/`
- **API Specifications**: `/docs-functionality/02-api-specifications.md`
- **Integration Guide**: `/docs/integration/`

---

**Version**: v1.0  
**Port**: 8100  
**Status**: ✅ Production Ready
