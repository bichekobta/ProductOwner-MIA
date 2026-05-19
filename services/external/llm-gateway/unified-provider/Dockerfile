# ============================================================================
# UNIFIED LLM PROVIDER - MULTI-STAGE DOCKERFILE
# ============================================================================
#
# This Dockerfile uses multi-stage builds to create optimized images for
# different environments (development, production).
#
# Stages:
#   1. deps-prod: Production dependencies only
#   2. deps-dev: All dependencies (prod + dev)
#   3. production: Production runtime (minimal, security-hardened)
#   4. development: Development runtime (with hot reload)
#
# Usage:
#   # Build for production
#   docker build --target production -t llm-unified-provider:prod .
#
#   # Build for development
#   docker build --target development -t llm-unified-provider:dev .
#
# ============================================================================

# ============================================================================
# Stage 1: Production Dependencies
# ============================================================================
FROM python:3.11-slim AS deps-prod

LABEL stage=deps-prod
LABEL description="Production dependencies stage"

WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        curl \
        ca-certificates && \
    rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install only production dependencies
# Filter out dev dependencies (pytest, black, etc.)
RUN grep -v -E "(pytest|black|isort|ruff|mypy|debugpy)" requirements.txt > requirements-prod.txt && \
    pip install --no-cache-dir --user -r requirements-prod.txt && \
    rm requirements.txt requirements-prod.txt

# ============================================================================
# Stage 2: Development Dependencies (All)
# ============================================================================
FROM python:3.11-slim AS deps-dev

LABEL stage=deps-dev
LABEL description="Development dependencies stage (all dependencies)"

WORKDIR /app

# Install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
        git && \
    rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY requirements.txt .

# Install ALL dependencies (including dev dependencies)
RUN pip install --no-cache-dir --user -r requirements.txt && \
    rm requirements.txt

# ============================================================================
# Stage 3: Production Runtime
# ============================================================================
FROM python:3.11-slim AS production

LABEL maintainer="AI Factory Team"
LABEL description="Unified LLM Provider - Production"
LABEL version="1.0.0"

# Environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PATH=/root/.local/bin:$PATH

WORKDIR /app

# Install runtime system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        curl \
        ca-certificates && \
    rm -rf /var/lib/apt/lists/*

# Copy production dependencies from deps-prod stage
COPY --from=deps-prod /root/.local /root/.local

# Copy application code
COPY app /app/app

# Create non-root user for security
RUN addgroup --system --gid 1001 appuser && \
    adduser --system --uid 1001 --gid 1001 appuser && \
    chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose application port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 --start-period=10s \
    CMD curl -f http://localhost:8000/health || exit 1

# Run application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]

# ============================================================================
# Stage 4: Development Runtime
# ============================================================================
FROM python:3.11-slim AS development

LABEL maintainer="AI Factory Team"
LABEL description="Unified LLM Provider - Development"
LABEL version="1.0.0-dev"

# Environment variables
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PATH=/root/.local/bin:$PATH \
    ENVIRONMENT=development \
    DEBUG=true

WORKDIR /app

# Install runtime system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
        git && \
    rm -rf /var/lib/apt/lists/*

# Copy ALL dependencies from deps-dev stage
COPY --from=deps-dev /root/.local /root/.local

# Copy application code
# Note: In development, this will typically be mounted as a volume
COPY app /app/app

# Expose application port and debug port
EXPOSE 8000
EXPOSE 5678

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 --start-period=10s \
    CMD curl -f http://localhost:8000/health || exit 1

# Run with hot reload
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--log-level", "debug"]

# ============================================================================
# BUILD INFORMATION
# ============================================================================
#
# Image sizes (approximate):
#   - deps-prod: ~500 MB (cached, not used in final image)
#   - deps-dev: ~600 MB (cached, not used in final image)
#   - production: ~280 MB (final optimized image)
#   - development: ~320 MB (final dev image with dev tools)
#
# Security features:
#   - Non-root user (appuser:1001)
#   - Minimal system dependencies
#   - No build tools in final image
#   - Health checks enabled
#   - No cache files (--no-cache-dir)
#
# Performance optimizations:
#   - Multi-stage builds for layer caching
#   - Shared dependency layers
#   - Minimal final image size
#   - Separate prod/dev images
#
# ============================================================================
