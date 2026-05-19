# syntax=docker/dockerfile:1.6
# ============================================
# AI Factory Frontend - OPTIMIZED Multi-Stage
# ============================================
# Stack: Next.js 16 + pnpm 10.17.1 + monorepo
# Targets: deps-prod → deps-dev → builder → runner (prod) | dev
# Optimizations: separate prod/dev deps, layer consolidation, security hardening
# ============================================

ARG ALPINE_VERSION=3.20
ARG NODE_VERSION=20-alpine${ALPINE_VERSION}
ARG PNPM_VERSION=10.17.1

# ============================================
# Stage: deps-prod - Production dependencies only
# ============================================
FROM node:${NODE_VERSION} AS deps-prod

RUN apk add --no-cache gcompat=1.1.0-r4 && \
    corepack enable && \
    corepack prepare pnpm@10.17.1 --activate

WORKDIR /app

# Copy only lockfile and package.json (cache optimization)
COPY pnpm-workspace.yaml pnpm-lock.yaml package.json ./
COPY services/frontend/package.json ./services/frontend/

# Install ONLY production dependencies
RUN --mount=type=cache,id=pnpm-prod,target=/root/.local/share/pnpm/store \
    pnpm install --frozen-lockfile --prod --filter=ai-factory-front

# ============================================
# Stage: deps-dev - All dependencies (dev + prod)
# ============================================
FROM node:${NODE_VERSION} AS deps-dev

RUN apk add --no-cache gcompat=1.1.0-r4 && \
    corepack enable && \
    corepack prepare pnpm@10.17.1 --activate

WORKDIR /app

COPY pnpm-workspace.yaml pnpm-lock.yaml package.json ./
COPY services/frontend/package.json ./services/frontend/

# Install ALL dependencies (including devDependencies for build)
RUN --mount=type=cache,id=pnpm-dev,target=/root/.local/share/pnpm/store \
    pnpm install --frozen-lockfile --filter=ai-factory-front

# ============================================
# Stage: builder - Build application
# ============================================
FROM node:${NODE_VERSION} AS builder

RUN corepack enable && \
    corepack prepare pnpm@10.17.1 --activate

WORKDIR /app

ENV NEXT_TELEMETRY_DISABLED=1 \
    NODE_ENV=production

# Copy workspace config
COPY pnpm-workspace.yaml pnpm-lock.yaml package.json ./

# Copy ALL dependencies from deps-dev (needed for build)
COPY --from=deps-dev /app/node_modules ./node_modules
COPY --from=deps-dev /app/services/frontend/node_modules ./services/frontend/node_modules

# Copy source code (AFTER deps for cache optimization)
COPY services/frontend ./services/frontend

WORKDIR /app/services/frontend

# Build-time variables (NEXT_PUBLIC_* required at build time)
ARG NEXT_PUBLIC_API_URL=http://rest-api:8000
ARG NEXT_PUBLIC_REST_API_URL=http://rest-api:8000
ARG NEXT_PUBLIC_USE_MOCK=false
ARG NEXT_PUBLIC_DEBUG=false

ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL} \
    NEXT_PUBLIC_REST_API_URL=${NEXT_PUBLIC_REST_API_URL} \
    NEXT_PUBLIC_USE_MOCK=${NEXT_PUBLIC_USE_MOCK} \
    NEXT_PUBLIC_DEBUG=${NEXT_PUBLIC_DEBUG}

# Build Next.js
RUN pnpm build

# ============================================
# Stage: runner - Production runtime (OPTIMIZED)
# ============================================
FROM node:${NODE_VERSION} AS runner

WORKDIR /app

ENV NODE_ENV=production \
    PORT=3000 \
    NEXT_TELEMETRY_DISABLED=1 \
    HOSTNAME=0.0.0.0

# Install minimal runtime dependencies in single layer
RUN apk add --no-cache dumb-init=1.2.5-r3 tini=0.19.0-r3 curl=8.14.1-r2 && \
    addgroup --system --gid 1001 nodejs && \
    adduser --system --uid 1001 nextjs && \
    # Remove package managers (security hardening)
    rm -rf /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/yarn /usr/local/bin/corepack && \
    # Create necessary directories
    mkdir -p /app/services/frontend && \
    chown -R nextjs:nodejs /app

# Copy ONLY standalone output (minimal footprint)
COPY --from=builder --chown=nextjs:nodejs /app/services/frontend/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/services/frontend/.next/static ./services/frontend/.next/static
COPY --from=builder --chown=nextjs:nodejs /app/services/frontend/public ./services/frontend/public

USER nextjs

EXPOSE 3000

# Optimized health check (simpler, faster)
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD node -e "require('http').get('http://127.0.0.1:3000/',r=>r.statusCode===200?process.exit(0):process.exit(1)).on('error',()=>process.exit(1))"

WORKDIR /app/services/frontend

# Use tini (lighter than dumb-init, same functionality)
ENTRYPOINT ["/sbin/tini", "--"]
CMD ["node", "server.js"]

# ============================================
# Stage: dev - Development (OPTIMIZED)
# ============================================
FROM node:${NODE_VERSION} AS dev

RUN apk add --no-cache gcompat=1.1.0-r4 && \
    corepack enable && \
    corepack prepare pnpm@10.17.1 --activate

WORKDIR /app

ENV NODE_ENV=development \
    PORT=3000 \
    NEXT_TELEMETRY_DISABLED=1

# Copy workspace files
COPY pnpm-workspace.yaml pnpm-lock.yaml package.json ./
COPY services/frontend/package.json ./services/frontend/

# Reuse deps-dev cache
COPY --from=deps-dev /app/node_modules ./node_modules
COPY --from=deps-dev /app/services/frontend/node_modules ./services/frontend/node_modules

# Copy source (will be overridden by volume mount)
COPY services/frontend ./services/frontend

WORKDIR /app/services/frontend

EXPOSE 3000 9229

# Simplified dev health check
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD node -e "require('http').get('http://127.0.0.1:3000/',r=>process.exit(r.statusCode===200?0:1)).on('error',()=>process.exit(1))"

CMD ["pnpm", "dev:debug"]
