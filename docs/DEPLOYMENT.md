# AI Factory - Deployment Guide

Complete guide for deploying the AI Factory platform in development and production environments.

---

## 📋 Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start](#quick-start)
3. [Configuration](#configuration)
4. [Authentication](#authentication)
5. [Monitoring & Observability](#monitoring--observability)
6. [Troubleshooting](#troubleshooting)
7. [Production Deployment](#production-deployment)

---

## 🔧 Prerequisites

### System Requirements

- **Docker**: 24.0+ ([Install Guide](https://docs.docker.com/get-docker/))
- **Docker Compose**: 2.20+ (included with Docker Desktop)
- **RAM**: 8GB minimum, 16GB recommended
- **Disk Space**: 20GB minimum
- **CPU**: 4 cores minimum, 8 cores recommended
- **OS**: Linux (Ubuntu 22.04+), macOS (12+), Windows (WSL2)

### Required Ports

Ensure the following ports are available:

| Service | Port | Purpose |
|---------|------|---------|
| Kong Gateway (Proxy) | 8080 | Main API gateway |
| Kong Admin API | 8090 | Gateway management |
| REST API | 8000 | Backend API (internal) |
| Orchestrator | 8100 | Orchestration service |
| Owner Agent | 8201 | Owner agent service |
| Developer Agent | 8202 | Developer agent service |
| Architect Agent | 8200 | Architect agent service |
| MCP Hub | 8001 | MCP tool hub |
| MCP Proxy | 8002 | MCP proxy service |
| Prometheus | 9090 | Metrics & monitoring |
| Grafana | 3001 | Dashboards & visualization |
| PostgreSQL | 5432 | Database (internal) |
| Redis | 6379 | Cache & sessions (internal) |
| Qdrant | 6333 | Vector database (internal) |

---

## 🚀 Quick Start

### 1. Clone Repository

```bash
git clone <repository-url>
cd ai-factory
```

### 2. Environment Setup

```bash
# Copy example environment file
cp .env.example .env

# Edit with your configuration
nano .env
```

**Minimum Required Variables**:

```env
# Environment
ENVIRONMENT=development

# Logging
LOG_LEVEL=INFO

# API Keys (if using external LLMs)
GROQ_API_KEY=your_groq_key_here
GEMINI_API_KEY=your_gemini_key_here

# CORS
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8080
```

### 3. Deploy Full Stack

```bash
# Start all services
docker compose up -d

# Check service status
docker compose ps

# View logs
docker compose logs -f
```

### 4. Wait for Services to be Ready

```bash
# Run health check script
./scripts/deployment/health_check.sh

# Or check manually
curl http://localhost:8080/healthz
```

Expected output:
```json
{"status":"ok","orchestrator":"http://orchestrator:8100"}
```

### 5. Access Services

Once all services are healthy:

- **Kong Gateway (API)**: http://localhost:8080
- **API Documentation**: http://localhost:8080/api/v1/docs
- **Prometheus Metrics**: http://localhost:9090
- **Grafana Dashboards**: http://localhost:3001 (admin/admin)

---

## ⚙️ Configuration

### Environment Variables

Full list of configuration options:

#### Core Services

```env
# Environment
ENVIRONMENT=development|staging|production
LOG_LEVEL=DEBUG|INFO|WARNING|ERROR

# CORS
CORS_ALLOWED_ORIGINS=http://localhost:3000

# Service URLs (auto-configured in Docker)
ORCHESTRATOR_URL=http://orchestrator:8100
OWNER_AGENT_URL=http://owner-agent:8201
ARCHITECT_AGENT_URL=http://architect-agent:8200
DEVELOPER_AGENT_URL=http://developer-agent:8202
```

#### Database & Cache

```env
# PostgreSQL
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DB=ai_factory

# Redis
REDIS_PASSWORD=  # Empty for development
REDIS_MAX_MEMORY=512mb
```

#### LLM Configuration

```env
# Groq (fast inference)
GROQ_API_KEY=your_key_here
GROQ_MODEL=llama-3.1-8b-instant

# Gemini (reasoning)
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-pro

# Codex (code generation)
CODEX_MODEL=llama-3.1-8b-instant
CODEX_SANDBOX=workspace-write
CODEX_APPROVAL_POLICY=never
```

#### Qdrant (Vector DB)

```env
QDRANT_URL=http://qdrant:6333
QDRANT_API_KEY=  # Optional
QDRANT_COLLECTION=ia_factory_context
QDRANT_VECTOR_SIZE=384
```

---

## 🔐 Authentication

### Register a New User

```bash
curl -X POST http://localhost:8080/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "username": "user",
    "password": "SecurePassword123!"
  }'
```

**Response**:
```json
{
  "user_id": "user",
  "email": "user@example.com",
  "username": "user"
}
```

### Login

```bash
TOKEN=$(curl -s -X POST http://localhost:8080/api/v1/auth/login \
  -d "username=user@example.com&password=SecurePassword123!" \
  | jq -r '.access_token')

echo "Token: $TOKEN"
```

### Use Authentication Token

```bash
# Create a session
curl -X POST http://localhost:8080/orchestrator/sessions \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"metadata": {"project": "my-app"}}'

# Get user sessions
curl http://localhost:8080/orchestrator/sessions/users/me/sessions \
  -H "Authorization: Bearer $TOKEN"

# Call Owner Agent
curl -X POST http://localhost:8080/v1/conversation \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "<session-id>",
    "message": "I need a web application for inventory management",
    "project_context": {}
  }'
```

---

## 📊 Monitoring & Observability

### Prometheus Metrics

Access Prometheus at **http://localhost:9090**

**Key Metrics**:
- `http_requests_total` - Total HTTP requests
- `http_request_duration_seconds` - Request latency
- `mcp_requests_total` - MCP tool calls
- `orchestrator_tasks_total` - Orchestrator tasks

**Example Queries**:

```promql
# Request rate (per second)
rate(http_requests_total[5m])

# P95 latency
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))

# Error rate
rate(http_requests_total{status=~"5.."}[5m]) / rate(http_requests_total[5m])
```

### Grafana Dashboards

Access Grafana at **http://localhost:3001**

**Default Credentials**: admin / admin (change on first login)

**Pre-configured Dashboards**:
1. **AI Factory Overview** - System health, request rates, errors
2. **Agent Performance** - Agent-specific metrics
3. **Infrastructure** - CPU, memory, disk usage

### Structured Logging

Logs are in JSON format for easy parsing:

```bash
# View logs with jq
docker compose logs rest-api | grep '{' | jq .

# Filter by level
docker compose logs rest-api | grep '{' | jq 'select(.level == "ERROR")'

# Filter by service
docker compose logs | grep '{' | jq 'select(.service == "orchestrator")'
```

### Alerts

Prometheus alerts are configured for:
- ✅ Service down (critical)
- ✅ High error rate (warning)
- ✅ High latency (warning)
- ✅ Redis/PostgreSQL down (critical)
- ✅ High memory/CPU usage (warning)
- ✅ Disk space low (critical)

View alerts at: **http://localhost:9090/alerts**

---

## 🐛 Troubleshooting

### Services Not Starting

```bash
# Check service status
docker compose ps

# View logs for specific service
docker compose logs <service-name>

# Restart service
docker compose restart <service-name>

# Rebuild and restart
docker compose build <service-name>
docker compose up -d <service-name>
```

### Port Conflicts

```bash
# Check what's using a port
lsof -i :8080  # macOS/Linux
netstat -ano | findstr :8080  # Windows

# Change port in docker-compose.yml
ports:
  - "8081:8080"  # External:Internal
```

### Database Connection Issues

```bash
# Check PostgreSQL logs
docker compose logs postgres

# Connect to PostgreSQL
docker compose exec postgres psql -U postgres -d ai_factory

# Reset database
docker compose down
docker volume rm ai-factory_postgres_data
docker compose up -d postgres
```

### Redis Connection Issues

```bash
# Check Redis logs
docker compose logs redis

# Test Redis connection
docker compose exec redis redis-cli ping
# Expected: PONG

# Check Redis keys
docker compose exec redis redis-cli --scan
```

### Agent Not Responding

```bash
# Check agent health
curl http://localhost:8201/healthz  # Owner Agent
curl http://localhost:8202/healthz  # Developer Agent
curl http://localhost:8200/healthz  # Architect Agent

# View agent logs
docker compose logs owner-agent --tail 50

# Restart agent
docker compose restart owner-agent
```

### Authentication Issues

```bash
# Verify token is valid
TOKEN="your_token_here"
curl http://localhost:8080/api/v1/auth/me \
  -H "Authorization: Bearer $TOKEN"

# Check if session exists
curl http://localhost:8080/orchestrator/sessions/<session-id> \
  -H "Authorization: Bearer $TOKEN"
```

### Performance Issues

```bash
# Check resource usage
docker stats

# Check Prometheus metrics
curl http://localhost:9090/api/v1/query?query=rate(http_requests_total[5m])

# View slow queries
docker compose logs orchestrator | grep -i "slow\|timeout"
```

---

## 🏭 Production Deployment

### Pre-Deployment Checklist

- [ ] Environment variables configured
- [ ] Secrets stored securely (not in .env)
- [ ] SSL/TLS certificates obtained
- [ ] Backup strategy defined
- [ ] Monitoring alerts configured
- [ ] Log aggregation setup
- [ ] Rate limiting configured
- [ ] CORS origins restricted
- [ ] Database backups scheduled
- [ ] Disaster recovery plan documented

### Security Hardening

#### 1. Change Default Credentials

```env
POSTGRES_PASSWORD=<strong-password>
GRAFANA_ADMIN_PASSWORD=<strong-password>
```

#### 2. Enable SSL/TLS

```yaml
# docker-compose.yml
kong:
  environment:
    KONG_SSL_CERT: /etc/kong/ssl/cert.pem
    KONG_SSL_CERT_KEY: /etc/kong/ssl/key.pem
  volumes:
    - ./ssl:/etc/kong/ssl:ro
```

#### 3. Restrict CORS

```env
CORS_ALLOWED_ORIGINS=https://your-domain.com
```

#### 4. Enable Rate Limiting

Rate limiting is already configured in Kong (1000 req/min per IP).

Adjust in `config/kong/kong.yml`:
```yaml
plugins:
  - name: rate-limiting
    config:
      minute: 100  # Stricter for production
```

#### 5. Secure Secrets Management

Use Docker secrets or external secret managers:

```bash
# Using Docker secrets
echo "my_secret_password" | docker secret create postgres_password -

# docker-compose.yml
services:
  postgres:
    secrets:
      - postgres_password
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/postgres_password

secrets:
  postgres_password:
    external: true
```

### Scaling

#### Horizontal Scaling

```yaml
# docker-compose.yml
orchestrator:
  deploy:
    replicas: 3
```

#### Resource Limits

```yaml
orchestrator:
  deploy:
    resources:
      limits:
        cpus: '2.0'
        memory: 2G
      reservations:
        cpus: '1.0'
        memory: 1G
```

### Backup Strategy

#### PostgreSQL Backup

```bash
# Manual backup
docker compose exec postgres pg_dump -U postgres ai_factory > backup.sql

# Automated daily backup (cron)
0 2 * * * cd /path/to/ai-factory && docker compose exec -T postgres pg_dump -U postgres ai_factory | gzip > backups/ai_factory_$(date +\%Y\%m\%d).sql.gz
```

#### Redis Backup

Redis automatically creates snapshots in the volume `redis_data`.

#### Qdrant Backup

```bash
# Create snapshot
curl -X POST http://localhost:6333/collections/ia_factory_context/snapshots

# Download snapshot
curl http://localhost:6333/collections/ia_factory_context/snapshots/<snapshot-name>
```

### Health Checks

```bash
# Run comprehensive validation
make validate-all

# Expected: All checks passing
```

### Maintenance

#### Update Services

```bash
# Pull latest images
docker compose pull

# Rebuild custom images
docker compose build

# Rolling update
docker compose up -d --no-deps --build <service-name>
```

#### Clean Up

```bash
# Remove unused images
docker system prune -a

# Remove old volumes (CAUTION: data loss)
docker volume prune
```

---

## 📞 Support

For issues and questions:

- **Documentation**: `/docs` directory
- **Health Checks**: `./scripts/deployment/health_check.sh`
- **Validation**: `make validate-all`
- **Logs**: `docker compose logs -f <service-name>`

---

## 📝 Additional Resources

- [Architecture Overview](./docs/implementation/ARCHITECTURE.md)
- [API Documentation](http://localhost:8080/api/v1/docs)
- [Implementation Plan](./docs/implementation/IMPLEMENTATION_PLAN_DETAILED.md)
- [Phase Completion Docs](./docs/implementation/)

---

**Last Updated**: October 28, 2025  
**Version**: 1.0.0  
**Status**: Production Ready ✅
