SHELL := /bin/bash
.DEFAULT_GOAL := help

COMPOSE ?= docker compose
COMPOSE_BASE := -f docker-compose.yml
COMPOSE_DEV := $(COMPOSE_BASE) -f docker-compose.dev.yml
COMPOSE_DEV_OBS := $(COMPOSE_BASE) -f docker-compose.dev.yml -f docker-compose.dev.observability.yml
COMPOSE_PROD := $(COMPOSE_BASE) -f docker-compose-prod.yml
COMPOSE_PROD_OBS := $(COMPOSE_BASE) -f docker-compose-prod.yml -f docker-compose.prod.observability.yml

LLM_DIR := services/external/llm-gateway/unified-provider
LLM_COMPOSE := $(COMPOSE) -f $(LLM_DIR)/docker-compose.yml --project-directory $(LLM_DIR)

CMD ?= /bin/bash
DEV_AGENT_TEST_ARGS ?= -v
LLM_TEST ?= all
SERVICE ?=
LOAD_MODE ?= web
LOAD_USERS ?=
LOAD_SPAWN_RATE ?=
LOAD_DURATION ?=
LLM_GATEWAY_HOST ?= http://localhost:8082
FRONTEND_DIR := services/frontend
FRONTEND_IMAGE ?= ai-factory-front
FRONTEND_VERSION ?= latest
FRONTEND_API_URL ?= http://backend:8000
API_URL ?= http://localhost:8080
MCP_HUB_URL ?= http://localhost:8001
MCP_PROXY_URL ?= http://localhost:8002
KONG_URL ?= http://localhost:8080
WORKSPACE_ID ?= 9deeae9d-363a-4b3f-864d-8f8ed745e62b
WORKSPACE_PATH ?= $(PWD)/workspace/$(WORKSPACE_ID)
UPLOAD_ARGS ?=
UPLOAD_CONTAINER ?= ia-factory-developer-agent
UPLOAD_REPO_NAME ?= cattle-management-system
UPLOAD_BRANCH ?= main
UPLOAD_USER_ID ?= manual-upload
UPLOAD_PROJECT_ID ?= b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f

.PHONY: \
	help env \
	up up-build down stop restart ps logs logs-service shell exec config build rebuild pull \
	dev-up dev-up-build dev-down dev-restart dev-logs dev-ps dev-build dev-rebuild dev-pull dev-shell \
	dev-obs-up dev-obs-up-build dev-obs-down dev-obs-restart dev-obs-logs dev-obs-ps dev-obs-build dev-obs-rebuild dev-obs-pull dev-obs-shell \
	prod-up prod-up-build prod-down prod-restart prod-logs prod-ps prod-build prod-rebuild prod-pull prod-shell \
	prod-obs-up prod-obs-up-build prod-obs-down prod-obs-restart prod-obs-logs prod-obs-ps prod-obs-build prod-obs-rebuild prod-obs-pull prod-obs-shell \
	frontend-install frontend-dev frontend-build frontend-start frontend-lint frontend-clean \
	frontend-docker-dev frontend-docker-build frontend-docker-deploy \
	dev-agent-tests dev-agent-benchmark dev-agent-benchmark-report \
	llm-up llm-down llm-logs llm-build llm-rebuild llm-ps llm-shell llm-tests \
	vault-init secrets-init \
	validate-all validate-phase3 validate-phase4 validate-kong validate-redis validate-prometheus validate-grafana pre-switch-checklist \
	test-sessions test-rate-limiting test-protected-endpoints test-observability-lite load-test \
	phase3-resilience-test phase4-security-test upload-workspace upload-workspace-container upload-workspace-interactive upload-cattle \
	rebuild-clean docker-prune docker-prune-all

help: ## Show this help
	@echo "Usage: make <target>"
	@echo ""
	@awk 'BEGIN {FS = ":.*##"} /^[a-zA-Z0-9_.-]+:.*##/ {printf "  %-28s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

env: ## Create .env from .env.example if missing
	@if [ ! -f .env ]; then cp .env.example .env; echo "Created .env from .env.example"; else echo ".env already exists"; fi

up: ## Start base stack (docker-compose.yml)
	@$(COMPOSE) $(COMPOSE_BASE) up -d

up-build: ## Build and start base stack
	@$(COMPOSE) $(COMPOSE_BASE) up -d --build

down: ## Stop and remove containers (base)
	@$(COMPOSE) $(COMPOSE_BASE) down

stop: ## Stop containers without removing (base)
	@$(COMPOSE) $(COMPOSE_BASE) stop

restart: ## Restart base stack
	@$(COMPOSE) $(COMPOSE_BASE) restart

ps: ## List containers (base)
	@$(COMPOSE) $(COMPOSE_BASE) ps

logs: ## Tail logs (base)
	@$(COMPOSE) $(COMPOSE_BASE) logs -f

logs-service: ## Tail logs for a service: make logs-service SERVICE=rest-api
	@if [ -z "$(SERVICE)" ]; then echo "SERVICE is required"; exit 1; fi
	@$(COMPOSE) $(COMPOSE_BASE) logs -f $(SERVICE)

shell: ## Open a shell in a service: make shell SERVICE=rest-api
	@if [ -z "$(SERVICE)" ]; then echo "SERVICE is required"; exit 1; fi
	@$(COMPOSE) $(COMPOSE_BASE) exec $(SERVICE) $(CMD)

exec: ## Run a command in a service: make exec SERVICE=rest-api CMD="ls -la"
	@if [ -z "$(SERVICE)" ]; then echo "SERVICE is required"; exit 1; fi
	@$(COMPOSE) $(COMPOSE_BASE) exec $(SERVICE) $(CMD)

config: ## Render compose config (base)
	@$(COMPOSE) $(COMPOSE_BASE) config

build: ## Build base images
	@$(COMPOSE) $(COMPOSE_BASE) build

rebuild: ## Rebuild base images without cache
	@$(COMPOSE) $(COMPOSE_BASE) build --no-cache

pull: ## Pull base images
	@$(COMPOSE) $(COMPOSE_BASE) pull

dev-up: ## Start dev stack (with hot reload)
	@$(COMPOSE) $(COMPOSE_DEV) up -d

dev-up-build: ## Build and start dev stack
	@$(COMPOSE) $(COMPOSE_DEV) up -d --build

dev-down: ## Stop and remove dev stack
	@$(COMPOSE) $(COMPOSE_DEV) down

dev-restart: ## Restart dev stack
	@$(COMPOSE) $(COMPOSE_DEV) restart

dev-ps: ## List containers (dev)
	@$(COMPOSE) $(COMPOSE_DEV) ps

dev-logs: ## Tail logs (dev)
	@$(COMPOSE) $(COMPOSE_DEV) logs -f

dev-build: ## Build dev images
	@$(COMPOSE) $(COMPOSE_DEV) build

dev-rebuild: ## Rebuild dev images without cache
	@$(COMPOSE) $(COMPOSE_DEV) build --no-cache

dev-pull: ## Pull dev images
	@$(COMPOSE) $(COMPOSE_DEV) pull

dev-shell: ## Open a shell in a dev service: make dev-shell SERVICE=rest-api
	@if [ -z "$(SERVICE)" ]; then echo "SERVICE is required"; exit 1; fi
	@$(COMPOSE) $(COMPOSE_DEV) exec $(SERVICE) $(CMD)

dev-obs-up: ## Start dev stack with observability
	@$(COMPOSE) $(COMPOSE_DEV_OBS) up -d

dev-obs-up-build: ## Build and start dev stack with observability
	@$(COMPOSE) $(COMPOSE_DEV_OBS) up -d --build

dev-obs-down: ## Stop and remove dev stack with observability
	@$(COMPOSE) $(COMPOSE_DEV_OBS) down

dev-obs-restart: ## Restart dev stack with observability
	@$(COMPOSE) $(COMPOSE_DEV_OBS) restart

dev-obs-ps: ## List containers (dev observability)
	@$(COMPOSE) $(COMPOSE_DEV_OBS) ps

dev-obs-logs: ## Tail logs (dev observability)
	@$(COMPOSE) $(COMPOSE_DEV_OBS) logs -f

dev-obs-build: ## Build dev observability images
	@$(COMPOSE) $(COMPOSE_DEV_OBS) build

dev-obs-rebuild: ## Rebuild dev observability images without cache
	@$(COMPOSE) $(COMPOSE_DEV_OBS) build --no-cache

dev-obs-pull: ## Pull dev observability images
	@$(COMPOSE) $(COMPOSE_DEV_OBS) pull

dev-obs-shell: ## Open a shell in a dev observability service: make dev-obs-shell SERVICE=prometheus
	@if [ -z "$(SERVICE)" ]; then echo "SERVICE is required"; exit 1; fi
	@$(COMPOSE) $(COMPOSE_DEV_OBS) exec $(SERVICE) $(CMD)

prod-up: ## Start prod stack
	@$(COMPOSE) $(COMPOSE_PROD) up -d

prod-up-build: ## Build and start prod stack
	@$(COMPOSE) $(COMPOSE_PROD) up -d --build

prod-down: ## Stop and remove prod stack
	@$(COMPOSE) $(COMPOSE_PROD) down

prod-restart: ## Restart prod stack
	@$(COMPOSE) $(COMPOSE_PROD) restart

prod-ps: ## List containers (prod)
	@$(COMPOSE) $(COMPOSE_PROD) ps

prod-logs: ## Tail logs (prod)
	@$(COMPOSE) $(COMPOSE_PROD) logs -f

prod-build: ## Build prod images
	@$(COMPOSE) $(COMPOSE_PROD) build

prod-rebuild: ## Rebuild prod images without cache
	@$(COMPOSE) $(COMPOSE_PROD) build --no-cache

prod-pull: ## Pull prod images
	@$(COMPOSE) $(COMPOSE_PROD) pull

prod-shell: ## Open a shell in a prod service: make prod-shell SERVICE=rest-api
	@if [ -z "$(SERVICE)" ]; then echo "SERVICE is required"; exit 1; fi
	@$(COMPOSE) $(COMPOSE_PROD) exec $(SERVICE) $(CMD)

prod-obs-up: ## Start prod stack with observability
	@$(COMPOSE) $(COMPOSE_PROD_OBS) up -d

prod-obs-up-build: ## Build and start prod stack with observability
	@$(COMPOSE) $(COMPOSE_PROD_OBS) up -d --build

prod-obs-down: ## Stop and remove prod stack with observability
	@$(COMPOSE) $(COMPOSE_PROD_OBS) down

prod-obs-restart: ## Restart prod stack with observability
	@$(COMPOSE) $(COMPOSE_PROD_OBS) restart

prod-obs-ps: ## List containers (prod observability)
	@$(COMPOSE) $(COMPOSE_PROD_OBS) ps

prod-obs-logs: ## Tail logs (prod observability)
	@$(COMPOSE) $(COMPOSE_PROD_OBS) logs -f

prod-obs-build: ## Build prod observability images
	@$(COMPOSE) $(COMPOSE_PROD_OBS) build

prod-obs-rebuild: ## Rebuild prod observability images without cache
	@$(COMPOSE) $(COMPOSE_PROD_OBS) build --no-cache

prod-obs-pull: ## Pull prod observability images
	@$(COMPOSE) $(COMPOSE_PROD_OBS) pull

prod-obs-shell: ## Open a shell in a prod observability service: make prod-obs-shell SERVICE=grafana
	@if [ -z "$(SERVICE)" ]; then echo "SERVICE is required"; exit 1; fi
	@$(COMPOSE) $(COMPOSE_PROD_OBS) exec $(SERVICE) $(CMD)

frontend-install: ## Install frontend dependencies
	@pnpm install

frontend-dev: ## Start frontend dev server
	@pnpm run dev:frontend

frontend-build: ## Build frontend
	@pnpm run build:frontend

frontend-start: ## Start frontend in production mode
	@pnpm run start:frontend

frontend-lint: ## Lint frontend
	@pnpm run lint:frontend

frontend-clean: ## Clean frontend dependencies and pnpm store
	@pnpm run clean

frontend-docker-dev: ## Start frontend docker dev stack
	@bash -s <<'BASH'
	set -e
	cd "$(FRONTEND_DIR)"
	if [ ! -f .env.local ]; then
	  cp .env.example .env.local
	  echo "NEXT_PUBLIC_USE_MOCK=true" >> .env.local
	  echo "NEXT_PUBLIC_DEBUG=true" >> .env.local
	fi
	docker compose -f docker-compose.dev.yml up
	BASH

frontend-docker-build: ## Build frontend docker image
	@bash -s <<'BASH'
	set -e
	cd "$(FRONTEND_DIR)"
	docker build \
	  --build-arg NEXT_PUBLIC_API_URL="$(FRONTEND_API_URL)" \
	  --build-arg NEXT_PUBLIC_USE_MOCK=false \
	  -t "$(FRONTEND_IMAGE):$(FRONTEND_VERSION)" \
	  -t "$(FRONTEND_IMAGE):latest" \
	  .
	docker images | grep -E "^$(FRONTEND_IMAGE)\s" || true
	BASH

frontend-docker-deploy: ## Deploy frontend docker stack (pull, build, up, healthcheck)
	@bash -s <<'BASH'
	set -e
	cd "$(FRONTEND_DIR)"
	git pull origin main
	docker build \
	  --build-arg NEXT_PUBLIC_API_URL="$(FRONTEND_API_URL)" \
	  --build-arg NEXT_PUBLIC_USE_MOCK=false \
	  -t "$(FRONTEND_IMAGE):$(FRONTEND_VERSION)" \
	  -t "$(FRONTEND_IMAGE):latest" \
	  .
	docker compose down
	docker compose up -d
	sleep 10
	curl -fsS http://localhost:3000/api/health > /dev/null
	docker compose ps
	BASH

dev-agent-tests: ## Run developer-agent tests (container must be up)
	@$(COMPOSE) $(COMPOSE_BASE) exec -T developer-agent pytest $(DEV_AGENT_TEST_ARGS)

dev-agent-benchmark: ## Run developer-agent benchmarks (container must be up)
	@$(COMPOSE) $(COMPOSE_BASE) exec -T developer-agent mkdir -p /app/.artifacts
	@$(COMPOSE) $(COMPOSE_BASE) exec -T developer-agent pytest tests/benchmarks -v --benchmark-only --benchmark-json=/app/.artifacts/benchmark.json

dev-agent-benchmark-report: ## Generate developer-agent benchmark report
	@$(COMPOSE) $(COMPOSE_BASE) exec -T developer-agent python /app/scripts/benchmark_report.py \
		--input /app/.artifacts/benchmark.json \
		--output /app/.artifacts/benchmark_report.md

llm-up: ## Start unified LLM provider stack
	@$(LLM_COMPOSE) up -d

llm-down: ## Stop and remove unified LLM provider stack
	@$(LLM_COMPOSE) down

llm-ps: ## List unified LLM provider containers
	@$(LLM_COMPOSE) ps

llm-logs: ## Tail unified LLM provider logs
	@$(LLM_COMPOSE) logs -f

llm-build: ## Build unified LLM provider images
	@$(LLM_COMPOSE) build

llm-rebuild: ## Rebuild unified LLM provider images without cache
	@$(LLM_COMPOSE) build --no-cache

llm-shell: ## Open a shell in unified provider: make llm-shell SERVICE=unified-provider
	@if [ -z "$(SERVICE)" ]; then echo "SERVICE is required"; exit 1; fi
	@$(LLM_COMPOSE) exec $(SERVICE) $(CMD)

llm-tests: ## Run unified provider tests: make llm-tests LLM_TEST=unit
	@bash -s <<'BASH'
	set -e
	cd "$(LLM_DIR)"
	if [ -z "$$VIRTUAL_ENV" ]; then
	  if [ -d "venv" ]; then
	    . venv/bin/activate
	  else
	    python3 -m venv venv
	    . venv/bin/activate
	  fi
	fi
	if ! python -c "import pytest" >/dev/null 2>&1; then
	  if [ -f requirements.txt ]; then
	    pip install -r requirements.txt
	  else
	    echo "requirements.txt not found; install dependencies manually" >&2
	    exit 1
	  fi
	fi
	case "$(LLM_TEST)" in
	  unit) pytest tests/ -m "unit or not integration" -v --tb=short ;;
	  integration) pytest tests/ -m integration -v --tb=short ;;
	  e2e) pytest tests/e2e/ -v --tb=short ;;
	  coverage) pytest tests/ --cov=app --cov-report=term-missing --cov-report=html:htmlcov --cov-report=xml -v ;;
	  fast) pytest tests/ -m "not slow" -v --tb=short ;;
	  all|"") pytest tests/ -v --tb=short ;;
	  watch)
	    if command -v pytest-watch >/dev/null 2>&1; then
	      pytest-watch -- tests/ -v --tb=short
	    else
	      echo "pytest-watch not installed; run: pip install pytest-watch" >&2
	      exit 1
	    fi
	    ;;
	  benchmark) pytest tests/benchmarks/ -v --tb=short --benchmark-only ;;
	  lint)
	    if command -v black >/dev/null 2>&1; then black --check app/ tests/; fi
	    if command -v ruff >/dev/null 2>&1; then ruff check app/ tests/; fi
	    if command -v mypy >/dev/null 2>&1; then mypy app/ --ignore-missing-imports; fi
	    ;;
	  ci)
	    if command -v black >/dev/null 2>&1; then black --check app/ tests/; fi
	    if command -v ruff >/dev/null 2>&1; then ruff check app/ tests/; fi
	    if command -v mypy >/dev/null 2>&1; then mypy app/ --ignore-missing-imports; fi
	    pytest tests/ --cov=app --cov-report=term-missing --cov-report=html:htmlcov --cov-report=xml -v
	    ;;
	  *) echo "Unknown LLM_TEST: $(LLM_TEST)" >&2; exit 1 ;;
	esac
	BASH

vault-init: ## Initialize Vault and seed secrets (multi-environment)
	@bash -s <<'BASH'
	set -e
	VAULT_URL="$${VAULT_URL:-http://localhost:8211}"
	MAX_RETRIES=30
	RETRY_INTERVAL=2
	wait_for_vault() {
	  for i in $$(seq 1 $$MAX_RETRIES); do
	    if curl -s "$${VAULT_URL}/healthz" >/dev/null 2>&1; then
	      return 0
	    fi
	    sleep $$RETRY_INTERVAL
	  done
	  echo "Vault not ready at $$VAULT_URL" >&2
	  return 1
	}
	generate_secret() {
	  local length=$${1:-32}
	  openssl rand -base64 "$$length" | tr -d '\n'
	}
	create_secret() {
	  local secret_name=$$1
	  local secret_value=$$2
	  local secret_description=$$3
	  curl -s -X POST "$${VAULT_URL}/v1/credentials" \
	    -H "Content-Type: application/json" \
	    -d "{
	      \"name\": \"$$secret_name\",
	      \"credential_type\": \"github\",
	      \"personal_token\": \"$$secret_value\",
	      \"description\": \"$$secret_description\"
	    }" | grep -q "\"id\""
	}
	wait_for_vault
	for env in development staging production; do
	  jwt_secret=$$(generate_secret 32)
	  postgres_password=$$(generate_secret 16)
	  redis_password=$$(generate_secret 16)
	  minio_access_key=$$(generate_secret 16)
	  minio_secret_key=$$(generate_secret 32)
	  create_secret "jwt_secret_$$env" "$$jwt_secret" "JWT signing secret for $$env" || true
	  create_secret "postgres_password_$$env" "$$postgres_password" "PostgreSQL password for $$env" || true
	  create_secret "redis_password_$$env" "$$redis_password" "Redis password for $$env" || true
	  create_secret "minio_access_key_$$env" "$$minio_access_key" "MinIO access key for $$env" || true
	  create_secret "minio_secret_key_$$env" "$$minio_secret_key" "MinIO secret key for $$env" || true
	done
	echo "Vault initialization completed"
	BASH

secrets-init: ## Initialize deployment secrets
	@bash -s <<'BASH'
	set -e
	BASE_DIR="$$(pwd)"
	SECRETS_DIR="$$BASE_DIR/secrets"
	ENV_FILE="$$BASE_DIR/.env"
	get_env_value() {
	  local key="$$1"
	  if [ -f "$$ENV_FILE" ]; then
	    grep "^$$key=" "$$ENV_FILE" | cut -d'=' -f2- | tr -d '"' | tr -d "'" | head -1
	  fi
	}
	create_secret() {
	  local secret_name="$$1"
	  local env_var="$$2"
	  local default_value="$$3"
	  local secret_file="$$SECRETS_DIR/$${secret_name}.txt"
	  if [ -f "$$secret_file" ]; then
	    return 0
	  fi
	  local value
	  value="$$(get_env_value "$$env_var")"
	  if [ -z "$$value" ] && [ -n "$$default_value" ]; then
	    value="$$default_value"
	  fi
	  if [ -z "$$value" ]; then
	    read -r -s -p "Enter value for $$env_var (or press Enter to skip): " value
	    echo ""
	  fi
	  if [ -z "$$value" ]; then
	    return 0
	  fi
	  echo -n "$$value" > "$$secret_file"
	  chmod 600 "$$secret_file"
	}
	if [ ! -d "$$SECRETS_DIR" ]; then
	  echo "secrets/ directory does not exist: $$SECRETS_DIR" >&2
	  exit 1
	fi
	create_secret "github_token" "GITHUB_TOKEN" ""
	create_secret "atlassian_api_token" "ATLASSIAN_API_TOKEN" ""
	create_secret "postgres_password" "POSTGRES_PASSWORD" "password"
	create_secret "openai_api_key" "OPENAI_API_KEY" ""
	create_secret "minio_access_key" "MINIO_ACCESS_KEY" "minioadmin"
	create_secret "minio_secret_key" "MINIO_SECRET_KEY" "minioadmin123"
	create_secret "groq_api_key" "GROQ_API_KEY" ""
	create_secret "gemini_api_key" "GEMINI_API_KEY" ""
	create_secret "qdrant_api_key" "QDRANT_API_KEY" ""
	create_secret "grafana_admin_password" "GF_SECURITY_ADMIN_PASSWORD" "admin"
	count=$$(ls -1 "$$SECRETS_DIR"/*.txt 2>/dev/null | wc -l | tr -d ' ')
	if [ "$$count" -eq 0 ]; then
	  echo "No secrets created" >&2
	  exit 1
	fi
	echo "Secrets created: $$count"
	BASH

validate-all: ## Validate all deployment phases
	@$(MAKE) validate-redis
	@$(MAKE) validate-prometheus
	@$(MAKE) validate-grafana
	@$(MAKE) validate-kong
	@$(MAKE) validate-phase3
	@$(MAKE) validate-phase4
	@$(MAKE) test-rate-limiting
	@$(MAKE) test-protected-endpoints
	@$(MAKE) test-sessions

validate-phase3: ## Validate phase 3
	@bash -s <<'BASH'
	set -e
	token=$$(curl -s -X POST http://localhost:8000/v1/auth/login \
	  -d "username=admin@aifactory.com&password=admin123" | jq -r '.access_token')
	if [ -z "$$token" ] || [ "$$token" = "null" ]; then
	  echo "Auth login failed" >&2
	  exit 1
	fi
	user_id=$$(curl -s http://localhost:8000/v1/auth/me -H "Authorization: Bearer $$token" | jq -r '.user_id')
	if [ "$$user_id" != "admin" ]; then
	  echo "Auth /me failed (user_id: $$user_id)" >&2
	  exit 1
	fi
	status=$$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/v1/auth/me -H "Authorization: Bearer invalid")
	if [ "$$status" != "401" ]; then
	  echo "Invalid token should return 401 (got $$status)" >&2
	  exit 1
	fi
	health=$$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/healthz)
	if [ "$$health" != "200" ]; then
	  echo "Health endpoint failed (status $$health)" >&2
	  exit 1
	fi
	swagger=$$(curl -s http://localhost:8000/docs | grep -c "swagger-ui" || true)
	if [ "$$swagger" -le 0 ]; then
	  echo "Swagger UI not available" >&2
	  exit 1
	fi
	openapi=$$(curl -s http://localhost:8000/openapi.json | jq -r '.paths | keys[] | select(contains(\"auth\"))' | wc -l | tr -d ' ')
	if [ "$$openapi" -lt 1 ]; then
	  echo "OpenAPI auth endpoints not found" >&2
	  exit 1
	fi
	echo "Phase 3 validation passed"
	BASH

validate-phase4: ## Validate phase 4
	@bash -s <<'BASH'
	set -e
	generate_traffic() {
	  local url="$$1"
	  for i in $$(seq 1 5); do
	    curl -s "$$url" >/dev/null 2>&1 || true
	  done
	}
	check_metrics() {
	  local name="$$1"
	  local port="$$2"
	  local metric="$$3"
	  metrics=$$(curl -s "http://localhost:$${port}/metrics")
	  if [ -z "$$metrics" ]; then
	    echo "$$name /metrics not responding" >&2
	    exit 1
	  fi
	  line=$$(echo "$$metrics" | grep "^$${metric}{" | head -1)
	  if [ -z "$$line" ]; then
	    echo "$$name metric $$metric not found (may not have data yet)" >&2
	  fi
	}
	generate_traffic http://localhost:8000/healthz
	generate_traffic http://localhost:8001/healthz
	generate_traffic http://localhost:8002/health
	generate_traffic http://localhost:8100/v1/health
	sleep 2
	check_metrics "REST API" "8000" "http_requests_total"
	check_metrics "MCP Hub" "8001" "mcp_requests_total"
	check_metrics "MCP Proxy" "8002" "proxy_requests_total"
	check_metrics "Orchestrator" "8100" "orchestrator_tasks_total"
	echo "Phase 4 validation passed"
	BASH

validate-kong: ## Validate Kong
	@bash -s <<'BASH'
	set -e
	docker ps --filter name=ia-factory-kong --format '{{.Status}}' | grep -q "Up"
	docker inspect --format='{{.State.Health.Status}}' ia-factory-kong | grep -q "healthy"
	curl -fsS http://localhost:8090/status >/dev/null
	curl -fsS http://localhost:8080/healthz >/dev/null
	plugins=$$(curl -s http://localhost:8090/plugins | jq -r '.data[].name' 2>/dev/null | sort -u)
	for p in rate-limiting correlation-id prometheus; do
	  if ! echo "$$plugins" | grep -q "$$p"; then
	    echo "Warning: Kong plugin not found: $$p" >&2
	  fi
	done
	echo "Kong validation passed"
	BASH

validate-redis: ## Validate Redis
	@bash -s <<'BASH'
	set -e
	docker ps | grep -q "ia-factory-redis"
	health=$$(docker inspect ia-factory-redis --format='{{.State.Health.Status}}' 2>/dev/null)
	if [ "$$health" != "healthy" ]; then
	  echo "Redis health: $$health" >&2
	  exit 1
	fi
	pong=$$(docker exec ia-factory-redis redis-cli ping 2>/dev/null)
	if [ "$$pong" != "PONG" ]; then
	  echo "Redis PING failed" >&2
	  exit 1
	fi
	aof=$$(docker exec ia-factory-redis redis-cli CONFIG GET appendonly | tail -1)
	if [ "$$aof" != "yes" ]; then
	  echo "Redis AOF not enabled" >&2
	  exit 1
	fi
	maxmem=$$(docker exec ia-factory-redis redis-cli CONFIG GET maxmemory | tail -1)
	if [ -z "$$maxmem" ]; then
	  echo "Redis maxmemory not set" >&2
	  exit 1
	fi
	docker exec ia-factory-redis redis-cli SET test_key "Hello Redis" >/dev/null 2>&1
	value=$$(docker exec ia-factory-redis redis-cli GET test_key 2>/dev/null)
	docker exec ia-factory-redis redis-cli DEL test_key >/dev/null 2>&1
	if [ "$$value" != "Hello Redis" ]; then
	  echo "Redis read/write failed" >&2
	  exit 1
	fi
	echo "Redis validation passed"
	BASH

validate-prometheus: ## Validate Prometheus
	@bash -s <<'BASH'
	set -e
	docker ps | grep -q "ia-factory-prometheus"
	health=$$(docker inspect ia-factory-prometheus --format='{{.State.Health.Status}}' 2>/dev/null)
	if [ "$$health" != "healthy" ]; then
	  echo "Prometheus health: $$health" >&2
	  exit 1
	fi
	curl -fsS http://localhost:9090/-/healthy | grep -q "Healthy"
	curl -fsS http://localhost:9090/-/ready >/dev/null || true
	target_count=$$(curl -s http://localhost:9090/api/v1/targets | python3 -c "import sys, json; data=json.load(sys.stdin); print(len(data['data']['activeTargets']))")
	if [ "$$target_count" -lt 1 ]; then
	  echo "No Prometheus targets found" >&2
	  exit 1
	fi
	config_status=$$(curl -s http://localhost:9090/api/v1/status/config | python3 -c "import sys, json; data=json.load(sys.stdin); print('OK' if data['status']=='success' else 'FAIL')")
	if [ "$$config_status" != "OK" ]; then
	  echo "Prometheus config status not OK" >&2
	  exit 1
	fi
	echo "Prometheus validation passed"
	BASH

validate-grafana: ## Validate Grafana
	@bash -s <<'BASH'
	set -e
	docker ps | grep -q "ia-factory-grafana"
	health=$$(docker inspect ia-factory-grafana --format='{{.State.Health.Status}}' 2>/dev/null)
	if [ "$$health" != "healthy" ]; then
	  echo "Grafana health: $$health" >&2
	  exit 1
	fi
	db_status=$$(curl -s http://localhost:3001/api/health | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('database',''))")
	if [ "$$db_status" != "ok" ]; then
	  echo "Grafana database status: $$db_status" >&2
	  exit 1
	fi
	login_status=$$(curl -s -o /dev/null -w "%{http_code}" -X POST http://localhost:3001/login -H "Content-Type: application/json" -d '{"user":"admin","password":"admin"}')
	if [ "$$login_status" != "200" ] && [ "$$login_status" != "302" ]; then
	  echo "Grafana login failed (status $$login_status)" >&2
	  exit 1
	fi
	ds_name=$$(curl -s -u admin:admin http://localhost:3001/api/datasources | python3 -c "import sys, json; data=json.load(sys.stdin); print(data[0]['name'] if data else '')")
	if [ "$$ds_name" != "Prometheus" ]; then
	  echo "Grafana datasource not Prometheus (got $$ds_name)" >&2
	  exit 1
	fi
	echo "Grafana validation passed"
	BASH

pre-switch-checklist: ## Pre-switch checklist (basic)
	@bash -s <<'BASH'
	set -e
	mkdir -p backups
	backup_file="backups/postgres_pre_switch_$$(date +%Y%m%d_%H%M%S).sql.gz"
	docker exec ia-factory-postgres pg_dump -U postgres -d ai_factory | gzip > "$$backup_file"
	if [ ! -s "$$backup_file" ]; then
	  echo "PostgreSQL backup failed" >&2
	  exit 1
	fi
	kong_backup="backups/kong_config_pre_switch_$$(date +%Y%m%d_%H%M%S).yml"
	cp services/core/api-layer/kong/kong.yml "$$kong_backup" 2>/dev/null || true
	if [ ! -f "$$kong_backup" ]; then
	  echo "Kong config backup not created" >&2
	fi
	docker ps | grep -q ia-factory-kong
	curl -fsS http://localhost:8090/status >/dev/null
	echo "Pre-switch checklist completed"
	BASH

test-sessions: ## Run session tests
	@bash -s <<'BASH'
	set -e
	token=$$(curl -s -X POST "$(API_URL)/api/v1/auth/login" \
	  -d "username=admin@aifactory.com&password=admin123" | jq -r '.access_token')
	if [ -z "$$token" ] || [ "$$token" = "null" ]; then
	  echo "Login failed" >&2
	  exit 1
	fi
	session_response=$$(curl -s -X POST "$(API_URL)/orchestrator/sessions" \
	  -H "Authorization: Bearer $$token" \
	  -H "Content-Type: application/json" \
	  -d '{"metadata": {"client": "test"}}')
	session_id=$$(echo "$$session_response" | jq -r '.session_id')
	if [ -z "$$session_id" ] || [ "$$session_id" = "null" ]; then
	  echo "Session creation failed: $$session_response" >&2
	  exit 1
	fi
	get_response=$$(curl -s "$(API_URL)/orchestrator/sessions/$$session_id" -H "Authorization: Bearer $$token")
	if [ "$$(echo "$$get_response" | jq -r '.session_id')" != "$$session_id" ]; then
	  echo "Session retrieval failed: $$get_response" >&2
	  exit 1
	fi
	list_response=$$(curl -s "$(API_URL)/orchestrator/sessions/users/me/sessions" -H "Authorization: Bearer $$token")
	if [ "$$(echo "$$list_response" | jq '. | length')" -le 0 ]; then
	  echo "No sessions found for user" >&2
	  exit 1
	fi
	curl -s -X DELETE "$(API_URL)/orchestrator/sessions/$$session_id" -H "Authorization: Bearer $$token" >/dev/null
	status=$$(curl -s -o /dev/null -w "%{http_code}" \
	  "$(API_URL)/orchestrator/sessions/$$session_id" -H "Authorization: Bearer $$token")
	if [ "$$status" != "404" ]; then
	  echo "Session delete failed (status: $$status)" >&2
	  exit 1
	fi
	echo "Session tests passed"
	BASH

test-rate-limiting: ## Run rate limiting tests
	@bash -s <<'BASH'
	set -e
	headers=$$(curl -sI "$(API_URL)/api/v1/health")
	limit_min=$$(echo "$$headers" | grep -i "X-RateLimit-Limit-Minute" | awk '{print $$2}' | tr -d '\r')
	remaining_min=$$(echo "$$headers" | grep -i "X-RateLimit-Remaining-Minute" | awk '{print $$2}' | tr -d '\r')
	if [ -z "$$limit_min" ] || [ -z "$$remaining_min" ]; then
	  echo "Rate limit headers missing" >&2
	  exit 1
	fi
	success=0
	for i in $$(seq 1 10); do
	  code=$$(curl -s -o /dev/null -w "%{http_code}" "$(API_URL)/api/v1/health")
	  if [ "$$code" != "429" ]; then
	    success=$$((success+1))
	  fi
	done
	first_remaining=$$(curl -sI "$(API_URL)/api/v1/health" | grep -i "X-RateLimit-Remaining-Minute" | awk '{print $$2}' | tr -d '\r')
	curl -s "$(API_URL)/api/v1/health" >/dev/null
	second_remaining=$$(curl -sI "$(API_URL)/api/v1/health" | grep -i "X-RateLimit-Remaining-Minute" | awk '{print $$2}' | tr -d '\r')
	if [ -n "$$first_remaining" ] && [ -n "$$second_remaining" ] && [ "$$second_remaining" -ge "$$first_remaining" ]; then
	  echo "Rate limit counter did not decrement" >&2
	  exit 1
	fi
	echo "Rate limiting tests passed (success $$success/10)"
	BASH

test-protected-endpoints: ## Run protected endpoints tests
	@bash -s <<'BASH'
	set -e
	api="$(API_URL)"
	failed=0
	token=$$(curl -s -X POST "$$api/api/v1/auth/login" \
	  -d "username=admin@aifactory.com&password=admin123" | jq -r '.access_token')
	if [ -z "$$token" ] || [ "$$token" = "null" ]; then
	  echo "Login failed" >&2
	  exit 1
	fi
	check_endpoint() {
	  name="$$1"
	  method="$$2"
	  path="$$3"
	  data="$$4"
	  no_auth="$$5"
	  with_auth="$$6"
	  if [ "$$method" = "POST" ]; then
	    status=$$(curl -s -o /dev/null -w "%{http_code}" -X POST "$$api$$path" -H "Content-Type: application/json" $${data:+-d "$$data"})
	  else
	    status=$$(curl -s -o /dev/null -w "%{http_code}" "$$api$$path")
	  fi
	  if [ "$$status" != "$$no_auth" ]; then
	    echo "Unexpected status without auth for $$name: $$status (expected $$no_auth)" >&2
	    failed=$$((failed+1))
	  fi
	  if [ "$$with_auth" != "skip" ]; then
	    if [ "$$method" = "POST" ]; then
	      status=$$(curl -s -o /dev/null -w "%{http_code}" -X POST "$$api$$path" -H "Authorization: Bearer $$token" -H "Content-Type: application/json" $${data:+-d "$$data"})
	    else
	      status=$$(curl -s -o /dev/null -w "%{http_code}" -H "Authorization: Bearer $$token" "$$api$$path")
	    fi
	    if [ "$$status" != "$$with_auth" ]; then
	      echo "Unexpected status with auth for $$name: $$status (expected $$with_auth)" >&2
	      failed=$$((failed+1))
	    fi
	  fi
	}
	check_endpoint "login" "POST" "/api/v1/auth/login" "username=admin@aifactory.com&password=admin123" "200" "skip"
	check_endpoint "sessions" "POST" "/orchestrator/sessions" '{"metadata": {"client": "test"}}' "401" "200"
	check_endpoint "sessions list" "GET" "/orchestrator/sessions/users/me/sessions" "" "401" "200"
	check_endpoint "projects list" "GET" "/orchestrator/projects" "" "401" "200"
	if [ "$$failed" -gt 0 ]; then
	  echo "Protected endpoints tests failed: $$failed" >&2
	  exit 1
	fi
	echo "Protected endpoints tests passed"
	BASH

test-observability-lite: ## Run lightweight observability checks
	@bash -s <<'BASH'
	set -e
	COMPOSE_LITE="docker compose -f docker-compose.yml -f docker-compose.dev.yml -f docker-compose.dev.observability.yml"
	CONTAINER_NAME="ia-factory-prometheus-lite"
	PROMETHEUS_URL="http://localhost:9090"
	EXPECTED_TARGETS=2
	test -f docker-compose.dev.observability.yml
	test -f config/prometheus/prometheus.lite.yml
	$$COMPOSE_LITE config >/dev/null
	if docker ps --format '{{.Names}}' | grep -q "^$$CONTAINER_NAME$$"; then
	  $$COMPOSE_LITE down
	  sleep 2
	fi
	$$COMPOSE_LITE up -d
	sleep 30
	docker ps --format '{{.Names}}' | grep -q "^$$CONTAINER_NAME$$"
	docker inspect $$CONTAINER_NAME --format='{{.State.Health.Status}}' | grep -q 'healthy'
	curl -fsS $$PROMETHEUS_URL/-/healthy | grep -q 'Prometheus is Healthy'
	curl -fsS $$PROMETHEUS_URL/-/ready | grep -q 'Prometheus is Ready'
	target_count=$$(curl -s $$PROMETHEUS_URL/api/v1/targets | python3 -c "import sys, json; data=json.load(sys.stdin); print(len(data['data']['activeTargets']))")
	if [ "$$target_count" -ne "$$EXPECTED_TARGETS" ]; then
	  echo "Expected $$EXPECTED_TARGETS targets, got $$target_count" >&2
	  exit 1
	fi
	echo "Observability lite checks passed"
	BASH

load-test: ## Run load test (locust)
	@bash -s -- "$(LOAD_MODE)" "$(LOAD_USERS)" "$(LOAD_SPAWN_RATE)" "$(LOAD_DURATION)" <<'BASH'
	set -e
	MODE="$${1:-web}"
	USERS="$$2"
	SPAWN_RATE="$$3"
	DURATION="$$4"
	HOST="$(LLM_GATEWAY_HOST)"
	LOCUSTFILE="tests/locustfile.py"
	VENV_PATH="venv"
	if [ ! -d "$$VENV_PATH" ]; then
	  python3 -m venv "$$VENV_PATH"
	fi
	. "$$VENV_PATH/bin/activate"
	if ! command -v locust >/dev/null 2>&1; then
	  pip install locust
	fi
	curl -fsS "$$HOST/health" >/dev/null
	case "$$MODE" in
	  web) locust -f "$$LOCUSTFILE" --host="$$HOST" --web-host=0.0.0.0 ;;
	  quick) locust -f "$$LOCUSTFILE" --host="$$HOST" --headless -u 10 -r 2 -t 60s ;;
	  normal) locust -f "$$LOCUSTFILE" --host="$$HOST" --headless -u 50 -r 5 -t 5m ;;
	  stress) locust -f "$$LOCUSTFILE" --host="$$HOST" --headless -u 100 -r 10 -t 10m ;;
	  endurance) locust -f "$$LOCUSTFILE" --host="$$HOST" --headless -u 20 -r 2 -t 30m ;;
	  custom)
	    if [ -z "$$USERS" ] || [ -z "$$SPAWN_RATE" ] || [ -z "$$DURATION" ]; then
	      echo "custom mode requires USERS, SPAWN_RATE, DURATION" >&2
	      exit 1
	    fi
	    locust -f "$$LOCUSTFILE" --host="$$HOST" --headless -u "$$USERS" -r "$$SPAWN_RATE" -t "$$DURATION"
	    ;;
	  *) echo "Unknown mode: $$MODE" >&2; exit 1 ;;
	esac
	BASH

phase3-resilience-test: ## Run phase 3 resilience checks
	@bash -s <<'BASH'
	set +e
	passed=0
	failed=0
	test_result() {
	  if [ $$1 -eq 0 ]; then
	    passed=$$((passed+1))
	  else
	    failed=$$((failed+1))
	    echo "FAIL: $$2" >&2
	  fi
	}
	metrics="$$(curl -s "$(MCP_HUB_URL)/metrics")"
	echo "$$metrics" | grep -q "mcp_circuit_breaker_state"
	test_result $$? "mcp_circuit_breaker_state exposed"
	echo "$$metrics" | grep -q "mcp_circuit_breaker_opens_total"
	test_result $$? "mcp_circuit_breaker_opens_total exposed"
	cb_state="$$(echo "$$metrics" | grep "^mcp_circuit_breaker_state" | head -1 | awk '{print $$2}')"
	[ "$$cb_state" = "0.0" ]
	test_result $$? "circuit breaker is CLOSED (0.0)"
	health="$$(curl -s "$(MCP_PROXY_URL)/health")"
	echo "$$health" | jq -e '.status == "healthy"' >/dev/null
	test_result $$? "proxy health status is healthy"
	echo "$$health" | jq -e '.process_alive == true' >/dev/null
	test_result $$? "proxy subprocess alive"
	proxy_status="$$(curl -s "$(MCP_PROXY_URL)/metrics" | grep "^proxy_subprocess_status" | awk '{print $$2}')"
	[ "$$proxy_status" = "1.0" ]
	test_result $$? "proxy_subprocess_status = 1.0"
	curl -s -X POST "$(KONG_URL)/mcp-hub/mcp/tools/call" \
	  -H "Content-Type: application/json" \
	  -d '{"name": "jira_get_issue", "arguments": {"key": "TEST-1"}}' | jq -e '.content' >/dev/null
	test_result $$? "tool call via Kong"
	headers="$$(curl -s -I -X POST "$(KONG_URL)/mcp-hub/mcp/tools/call" -H "Content-Type: application/json" -d '{"name": "jira_get_issue", "arguments": {"key": "TEST-1"}}' | grep -i "x-correlation-id")"
	[ -n "$$headers" ]
	test_result $$? "x-correlation-id present"
	echo "$$metrics" | grep -q "mcp_retry_attempts_total"
	test_result $$? "mcp_retry_attempts_total metric"
	echo "$$(curl -s "$(MCP_PROXY_URL)/metrics")" | grep -q "proxy_subprocess_restarts_total"
	test_result $$? "proxy_subprocess_restarts_total metric"
	concurrent="$$(echo "$$metrics" | grep "^mcp_concurrent_requests" | awk '{print $$2}')"
	[ -n "$$concurrent" ]
	test_result $$? "mcp_concurrent_requests metric"
	for i in $$(seq 1 10); do curl -s "$(MCP_HUB_URL)/health" >/dev/null & done
	wait
	test_result 0 "concurrent health checks completed"
	echo "Phase 3 resilience tests: $$passed passed, $$failed failed"
	if [ $$failed -gt 0 ]; then
	  exit 1
	fi
	BASH

phase4-security-test: ## Run phase 4 security checks
	@bash -s <<'BASH'
	set +e
	passed=0
	failed=0
	test_result() {
	  if [ $$1 -eq 0 ]; then
	    passed=$$((passed+1))
	  else
	    failed=$$((failed+1))
	    echo "FAIL: $$2" >&2
	  fi
	}
	base="$(MCP_HUB_URL)"
	headers="$$(curl -s -D - "$$base/health" -o /dev/null)"
	echo "$$headers" | grep -qi "x-content-type-options: nosniff"
	test_result $$? "X-Content-Type-Options header"
	echo "$$headers" | grep -qi "x-frame-options: DENY"
	test_result $$? "X-Frame-Options header"
	echo "$$headers" | grep -qi "x-xss-protection"
	test_result $$? "X-XSS-Protection header"
	echo "$$headers" | grep -qi "referrer-policy"
	test_result $$? "Referrer-Policy header"
	echo "$$headers" | grep -qi "content-security-policy"
	test_result $$? "Content-Security-Policy header"
	long_string="$$(python3 -c 'print(\"A\"*300)')"
	resp="$$(curl -s -o /dev/null -w "%{http_code}" -X POST "$$base/mcp/tools/call" -H "Content-Type: application/json" -d "{\"name\":\"jira_create_issue\",\"arguments\":{\"project_key\":\"TEST\",\"summary\":\"$$long_string\",\"issue_type\":\"Task\"}}")"
	[ "$$resp" = "400" ] || [ "$$resp" = "422" ]
	test_result $$? "payload length rejected"
	resp="$$(curl -s -o /dev/null -w "%{http_code}" -X POST "$$base/mcp/tools/call" -H "Content-Type: application/json" -d '{"name":"jira_create_issue","arguments":{"project_key":"TEST","summary":"Valid","issue_type":"Task","malicious_field":"hack"}}')"
	[ "$$resp" = "400" ] || [ "$$resp" = "422" ]
	test_result $$? "extra fields rejected"
	resp="$$(curl -s -o /dev/null -w "%{http_code}" -X POST "$$base/mcp/tools/call" -H "Content-Type: application/json" -d '{"name":"jira_create_issue","arguments":{"project_key":"test-invalid!","summary":"Test","issue_type":"Task"}}')"
	[ "$$resp" = "400" ] || [ "$$resp" = "422" ]
	test_result $$? "invalid project key rejected"
	resp="$$(curl -s -o /dev/null -w "%{http_code}" -X POST "$$base/mcp/tools/call" -H "Content-Type: application/json" -d '{"name":"github_search_code","arguments":{"query":"test; rm -rf /"}}')"
	[ "$$resp" = "400" ] || [ "$$resp" = "422" ]
	test_result $$? "shell injection rejected"
	resp="$$(curl -s -o /dev/null -w "%{http_code}" -X POST "$$base/mcp/tools/call" -H "Content-Type: application/json" -d '{"name":"jira_create_issue","arguments":{"project_key":"TEST","summary":"<script>alert(1)</script>","issue_type":"Task"}}')"
	[ "$$resp" != "500" ]
	test_result $$? "HTML input does not crash server"
	resp="$$(curl -s -o /dev/null -w "%{http_code}" -X POST "$$base/mcp/tools/call" -H "Content-Type: application/json" -d '{"name":"jira_search_issues","arguments":{"jql":"project=TEST OR 1=1-- "}}')"
	[ "$$resp" != "500" ]
	test_result $$? "SQL injection does not crash server"
	logs="$$(docker compose logs --tail=50 mcp-hub 2>&1)"
	if echo "$$logs" | grep -q "PydanticUserError"; then
	  test_result 1 "validators module loaded without Pydantic error"
	else
	  test_result 0 "validators module loaded without Pydantic error"
	fi
	err_headers="$$(curl -s -D - "$$base/nonexistent" -o /dev/null)"
	echo "$$err_headers" | grep -qi "x-content-type-options"
	test_result $$? "security headers on error responses"
	metrics_status="$$(curl -s -o /dev/null -w "%{http_code}" "$$base/metrics")"
	[ "$$metrics_status" = "200" ]
	test_result $$? "/metrics accessible"
	echo "Phase 4 security tests: $$passed passed, $$failed failed"
	if [ $$failed -gt 0 ]; then
	  exit 1
	fi
	BASH

upload-workspace: ## Upload a workspace via python script
	@bash -s <<'BASH'
	set -e
	if [ ! -d "$(WORKSPACE_PATH)" ]; then
	  echo "Workspace not found: $(WORKSPACE_PATH)" >&2
	  exit 1
	fi
	python3 scripts/upload_workspace_to_github.py --workspace "$(WORKSPACE_PATH)" $(UPLOAD_ARGS)
	BASH

upload-workspace-container: ## Upload workspace from developer-agent container
	@bash -s <<'BASH'
	set -e
	if [ ! -d "$(WORKSPACE_PATH)" ]; then
	  echo "Workspace not found: $(WORKSPACE_PATH)" >&2
	  exit 1
	fi
	if ! docker ps --format "{{.Names}}" | grep -q "^$(UPLOAD_CONTAINER)$$"; then
	  echo "Container not running: $(UPLOAD_CONTAINER)" >&2
	  exit 1
	fi
	docker exec "$(UPLOAD_CONTAINER)" test -f /app/scripts/upload_workspace_to_github.py || \
	  docker cp scripts/upload_workspace_to_github.py "$(UPLOAD_CONTAINER):/app/scripts/"
	docker exec -it "$(UPLOAD_CONTAINER)" python3 /app/scripts/upload_workspace_to_github.py \
	  --workspace "/workspace/$(WORKSPACE_ID)" $(UPLOAD_ARGS)
	BASH

upload-workspace-interactive: ## Interactive workspace upload via container
	@bash -s <<'BASH'
	set -e
	if ! docker ps --format "{{.Names}}" | grep -q "^$(UPLOAD_CONTAINER)$$"; then
	  echo "Container not running: $(UPLOAD_CONTAINER)" >&2
	  exit 1
	fi
	read -r -p "GitHub owner: " owner
	read -r -p "Repository name: " repo
	read -r -p "Branch (default: main): " branch
	branch=$${branch:-main}
	read -r -p "Commit message (optional): " message
	read -r -p "Project ID (optional): " project_id
	read -r -p "User ID (optional): " user_id
	docker cp scripts/upload_workspace_to_github.py "$(UPLOAD_CONTAINER):/tmp/upload_workspace_to_github.py" 2>/dev/null || true
	cmd="python3 /tmp/upload_workspace_to_github.py --workspace /workspace/$(WORKSPACE_ID) --owner '$$owner' --repo '$$repo' --branch '$$branch'"
	[ -n "$$message" ] && cmd="$$cmd --message '$$message'"
	[ -n "$$project_id" ] && cmd="$$cmd --project-id '$$project_id'"
	[ -n "$$user_id" ] && cmd="$$cmd --user-id '$$user_id'"
	cmd="$$cmd --mcp-hub-url http://mcp-hub:8001"
	docker exec -it "$(UPLOAD_CONTAINER)" bash -c "$$cmd"
	BASH

upload-cattle: ## Upload cattle management project with events
	@bash -s <<'BASH'
	set -e
	if ! docker ps --format "{{.Names}}" | grep -q "^$(UPLOAD_CONTAINER)$$"; then
	  echo "Container not running: $(UPLOAD_CONTAINER)" >&2
	  exit 1
	fi
	if [ -z "$$SESSION_ID" ]; then
	  read -r -p "Session ID: " SESSION_ID
	fi
	if [ -z "$$SESSION_ID" ]; then
	  echo "Session ID is required" >&2
	  exit 1
	fi
	docker exec -i "$(UPLOAD_CONTAINER)" python /scripts/upload_project_to_github_with_events.py \
	  --workspace "/workspace/$(UPLOAD_PROJECT_ID)" \
	  --project-id "$(UPLOAD_PROJECT_ID)" \
	  --user-id "$(UPLOAD_USER_ID)" \
	  --session-id "$$SESSION_ID" \
	  --repo-name "$(UPLOAD_REPO_NAME)" \
	  --branch "$(UPLOAD_BRANCH)"
	BASH

rebuild-clean: ## Full docker rebuild and cleanup (no cache)
	@docker image prune -af
	@$(COMPOSE) $(COMPOSE_BASE) down
	@$(COMPOSE) $(COMPOSE_BASE) build --no-cache
	@$(COMPOSE) $(COMPOSE_BASE) up -d
	@docker system df

docker-prune: ## Remove unused docker data (safe)
	@docker system prune -f

docker-prune-all: ## Remove unused docker data including volumes (destructive)
	@docker system prune -a --volumes -f
