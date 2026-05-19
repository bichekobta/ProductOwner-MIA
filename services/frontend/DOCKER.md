# Docker Setup - AI Factory Frontend

## Arquitectura

Dockerfile multi-stage **optimizado** para Next.js 16 + pnpm + monorepo:

```
deps-prod (solo prod)    deps-dev (all deps)
        ↘                    ↓
         → builder (build) ←
               ↓
        runner (prod, optimizado)
               ↓
        dev (hot reload, cache deps-dev)
```

**Características**:
- Cache optimizado (lockfile-first, code-last)
- Lockfile frozen (reproducibilidad 100%)
- Deps separados (prod vs dev → caches independientes)
- Capas consolidadas (menos overhead)
- Health checks rápidos (5s timeout, 40s start)
- Init ligero (tini 8KB)
- Dev builds rápidos (reutiliza cache deps-dev)
- Prod standalone real (sin volúmenes)

---

## Quick Start

### Producción (desde raíz del proyecto)
```bash
# Desde la raíz del monorepo
docker compose up frontend -d --build

# O standalone
docker build --target runner \
  --build-arg NEXT_PUBLIC_API_URL=http://rest-api:8000 \
  -t ai-factory-front:prod \
  -f services/frontend/Dockerfile \
  .
```

### Desarrollo (hot reload + debugger)
```bash
# Desde la raíz del monorepo
FRONTEND_TARGET=dev docker compose up frontend --build

# Para hot reload, crear docker-compose.override.yml con volumes:
# volumes:
#   - ./services/frontend/src:/app/services/frontend/src:delegated
#   - ./services/frontend/public:/app/services/frontend/public:delegated

# Debugger disponible en localhost:9229
```

### Staging
```bash
docker build --target runner \
  --build-arg NEXT_PUBLIC_API_URL=https://api.staging.com \
  --build-arg NEXT_PUBLIC_DEBUG=true \
  -t ai-factory-front:staging \
  ../../..
```

---

## Build Targets

### `runner` (producción)
- Next.js standalone output
- No package managers en runtime (hardening)
- Usuario no-root (nextjs:nodejs, uid 1001)
- Imagen optimizada (~223MB)
- Sin volúmenes (immutable)
- Health check: 5s timeout, 40s start

### `dev` (desarrollo)
- Todas las deps (incluye devDependencies)
- Inspector habilitado (puerto 9229)
- Hot reload via volúmenes (configurar en override)
- Turbopack dev server
- Health check: 5s timeout, 60s start

---

## Build Arguments

Variables `NEXT_PUBLIC_*` requeridas en **build time**:

```bash
docker build --target runner \
  --build-arg NEXT_PUBLIC_API_URL=http://api:8000 \
  --build-arg NEXT_PUBLIC_REST_API_URL=http://api:8000 \
  --build-arg NEXT_PUBLIC_USE_MOCK=false \
  --build-arg NEXT_PUBLIC_DEBUG=false \
  -t app:prod \
  ../../..
```

---

## Cache Strategy

**deps stage**: Solo lockfile + package.json → instala deps
```dockerfile
COPY pnpm-lock.yaml package.json ./
RUN pnpm install --frozen-lockfile
```

**builder stage**: Copia deps (no reinstala), luego código
```dockerfile
COPY --from=deps /app/node_modules ./node_modules
COPY services/frontend ./services/frontend
RUN pnpm build
```

**Resultado**: Cambio de código NO invalida cache de deps → rebuild rápido

---

## Troubleshooting

### "Module not found" en runtime
**Causa**: Deps no copiadas desde stage `deps`

**Fix**: Verificar que exista:
```dockerfile
COPY --from=deps /app/node_modules ./node_modules
```

### Cache no se reutiliza
**Causa**: Lockfile cambió o código copiado antes de deps

**Fix**:
1. Verificar `pnpm-lock.yaml` no tiene cambios
2. Asegurar que código se copia DESPUÉS de instalar deps

### Hot reload no funciona en dev
**Causa**: Volúmenes no montados

**Fix**: Crear `docker-compose.override.yml` en la raíz con:
```yaml
services:
  frontend:
    volumes:
      - ./services/frontend/src:/app/services/frontend/src:delegated
      - ./services/frontend/public:/app/services/frontend/public:delegated
```

### Build args no aplicados
**Causa**: Variables `NEXT_PUBLIC_*` deben estar en build time

**Fix**: Pasar con `--build-arg` o definir en `docker-compose.yml`:
```yaml
args:
  NEXT_PUBLIC_API_URL: ${NEXT_PUBLIC_API_URL}
```

---

## Health Checks

Todos los targets incluyen health check:

```bash
# Verificar manualmente
docker exec <container> node -e "require('http').get({host:'127.0.0.1',port:3000,path:'/'}, (r) => console.log(r.statusCode))"

# Ver status
docker ps  # Debería mostrar "healthy"
```

---

## Security

- Non-root user (`nextjs:nodejs`, uid 1001)
- Package managers eliminados en runtime
- Lockfile frozen (previene modificaciones)
- Imagen mínima (menor superficie de ataque)
- Tini para signal handling (8KB, ligero)

---

## Comandos Útiles

```bash
# Ver layers del build
docker history ai-factory-front:prod --human

# Inspeccionar imagen
docker inspect ai-factory-front:prod

# Ver tamaño
docker images | grep ai-factory-front

# Rebuild forzado (sin cache)
docker build --no-cache --target runner -t app:prod ../../..

# Logs en tiempo real
docker compose logs -f frontend

# Shell dentro del container (debug)
docker exec -it ia-factory-frontend sh
```

---

## CI/CD Integration

### Build para deploy
```bash
docker build \
  --target runner \
  --build-arg NEXT_PUBLIC_API_URL=${API_URL} \
  -t registry.example.com/ai-factory-front:${GIT_SHA} \
  ../../..

docker push registry.example.com/ai-factory-front:${GIT_SHA}
```

### Multi-stage pipeline
```yaml
# .github/workflows/deploy.yml
- name: Build
  run: |
    docker build \
      --target runner \
      --build-arg NEXT_PUBLIC_API_URL=${{ secrets.API_URL }} \
      -t ai-factory-front:${{ github.sha }} \
      services/frontend/../../..
```

---

## Notas

- **Context root**: Siempre desde raíz del monorepo (`../../..`) para acceder a `pnpm-workspace.yaml`
- **Node version**: 20-alpine (Next.js 16 requiere >=20.9.0)
- **pnpm version**: 10.17.1 (pinned para reproducibilidad)
- **Output mode**: `standalone` configurado en [next.config.ts:4](next.config.ts#L4)
