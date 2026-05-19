##  Guía de Testing - LLM Unified Provider

**Versión**: 1.0.0
**Fecha**: 2026-01-06

Esta guía proporciona instrucciones completas para ejecutar todos los tests del sistema, desde tests unitarios hasta tests de integración y performance.

---

##  Tabla de Contenidos

1. [Setup Inicial](#setup-inicial)
2. [Tests Unitarios](#tests-unitarios)
3. [Tests de Integración](#tests-de-integración)
4. [Tests E2E](#tests-e2e)
5. [Tests de Performance](#tests-de-performance)
6. [Testing Manual](#testing-manual)
7. [CI/CD Testing](#cicd-testing)
8. [Troubleshooting](#troubleshooting)

---

##  Setup Inicial

### Opción 1: Usando Docker (Recomendado)

```bash
# 1. Build imagen de desarrollo
docker build --target development -t llm-unified:dev .

# 2. Ejecutar tests en contenedor
docker run --rm \
  -v $(pwd):/app \
  llm-unified:dev \
  pytest -v

# 3. Con cobertura
docker run --rm \
  -v $(pwd):/app \
  llm-unified:dev \
  pytest --cov=app --cov-report=html
```

### Opción 2: Ambiente Local

```bash
# 1. Crear entorno virtual
python3 -m venv venv
source venv/bin/activate  # En Windows: venv\Scripts\activate

# 2. Instalar dependencias
pip install -r requirements.txt

# 3. Configurar variables de entorno
cp .env.example .env
# Editar .env con tus valores (opcional para tests con mocks)

# 4. Ejecutar tests
pytest -v
```

---

##  Tests Unitarios

### Ejecutar Todos los Tests Unitarios

```bash
# Opción 1: Usando script wrapper
make llm-tests LLM_TEST=unit

# Opción 2: Directamente con pytest
pytest tests/ -m "unit or not integration" -v
```

### Tests por Módulo

#### 1. Tests del Core

```bash
# Base provider y modelos
pytest tests/test_base_provider.py -v

# Registry pattern
pytest tests/test_provider_registry.py -v

# Factory pattern
pytest tests/test_provider_factory.py -v
```

#### 2. Tests de Cache

```bash
pytest tests/test_cache.py -v
```

#### 3. Tests de Plugins

```bash
pytest tests/test_plugins.py -v
```

### Resultado Esperado

```
tests/test_base_provider.py ✓✓✓✓✓ (40 tests)
tests/test_provider_registry.py ✓✓✓✓✓ (30 tests)
tests/test_provider_factory.py ✓✓✓✓✓ (25 tests)
tests/test_cache.py ✓✓✓✓✓ (35 tests)
tests/test_plugins.py ✓✓✓✓✓ (19 tests)

====== 149 passed in 2.45s ======
```

---

##  Tests de Integración

Los tests de integración validan múltiples componentes trabajando juntos.

### Tests de Integración con Mocks

```bash
# Ejecutar solo tests de integración
make llm-tests LLM_TEST=integration

# O directamente
pytest tests/ -m integration -v
```

### Tests con Providers Reales (Opcional)

Para ejecutar tests con APIs reales, configura las API keys:

```bash
# 1. Configurar .env con API keys reales
export GROQ_API_KEY="gsk_..."
export DEEPSEEK_API_KEY="sk-..."
# etc.

# 2. Ejecutar tests de integración
pytest tests/ -m integration -v
```

** Nota**: Los tests con APIs reales consumirán créditos/tokens.

---

##  Tests E2E

Los tests End-to-End validan el sistema completo a través de la API HTTP.

### Ejecutar Tests E2E

```bash
# Opción 1: Con script
make llm-tests LLM_TEST=e2e

# Opción 2: Directamente
pytest tests/e2e/ -v

# Opción 3: Con coverage
pytest tests/e2e/ --cov=app -v
```

### Tests E2E Individuales

```bash
# Solo tests de health endpoints
pytest tests/e2e/test_api_endpoints.py::TestHealthEndpoints -v

# Solo tests de chat completion
pytest tests/e2e/test_api_endpoints.py::TestChatCompletionEndpoints -v

# Solo tests de cache
pytest tests/e2e/test_api_endpoints.py::TestCacheEndpoints -v
```

### E2E con Servidor en Ejecución

```bash
# Terminal 1: Iniciar servidor
uvicorn app.main:app --reload

# Terminal 2: Ejecutar tests E2E
pytest tests/e2e/ -v
```

### Resultado Esperado

```
tests/e2e/test_api_endpoints.py::TestHealthEndpoints ✓✓✓
tests/e2e/test_api_endpoints.py::TestProviderEndpoints ✓✓✓
tests/e2e/test_api_endpoints.py::TestModelEndpoints ✓✓
tests/e2e/test_api_endpoints.py::TestChatCompletionEndpoints ✓✓✓✓✓✓
tests/e2e/test_api_endpoints.py::TestCacheEndpoints ✓✓✓
tests/e2e/test_api_endpoints.py::TestRootEndpoint ✓
tests/e2e/test_api_endpoints.py::TestErrorHandling ✓✓✓

====== 23 passed in 3.12s ======
```

---

##  Tests de Performance

Los benchmarks miden latencia, throughput y uso de recursos.

### Ejecutar Benchmarks

```bash
# Opción 1: Con script
make llm-tests LLM_TEST=benchmark

# Opción 2: Directamente
pytest tests/benchmarks/ -v --benchmark-only

# Con estadísticas detalladas
pytest tests/benchmarks/ -v --benchmark-only --benchmark-verbose
```

### Benchmarks Específicos

```bash
# Solo latencia
pytest tests/benchmarks/test_performance.py::TestLatencyBenchmarks -v

# Solo throughput
pytest tests/benchmarks/test_performance.py::TestThroughputBenchmarks -v

# Comparación de providers
pytest tests/benchmarks/test_performance.py::TestProviderComparison -v
```

### Resultado Esperado

```
Name (time in ms)                           Min       Max      Mean    StdDev
---------------------------------------------------------------------------
test_chat_completion_latency              1.234     2.456    1.567    0.234
test_health_check_latency                 0.123     0.456    0.234    0.056
test_cache_key_generation                 0.012     0.034    0.018    0.004
test_groq_provider_latency                1.234     2.567    1.678    0.245
test_deepseek_provider_latency            1.345     2.678    1.789    0.256

====== 15 passed in 12.45s ======
```

---

##  Testing Manual

### 1. Health Check

```bash
# Iniciar servidor
uvicorn app.main:app --reload

# En otra terminal
curl http://localhost:8000/health | jq
```

**Resultado Esperado**:
```json
{
  "status": "healthy",
  "providers": {
    "groq": {"status": "healthy", "latency_ms": 245.3},
    "deepseek": {"status": "healthy", "latency_ms": 512.7}
  },
  "cache": {"status": "healthy", "connected": true},
  "total_providers": 2,
  "healthy_providers": 2
}
```

### 2. Listar Providers

```bash
curl http://localhost:8000/providers | jq
```

**Resultado Esperado**:
```json
{
  "providers": [
    {
      "name": "groq",
      "status": "healthy",
      "models_count": 8
    },
    {
      "name": "deepseek",
      "status": "healthy",
      "models_count": 3
    }
  ]
}
```

### 3. Listar Modelos

```bash
curl http://localhost:8000/models | jq
```

**Resultado Esperado**:
```json
{
  "object": "list",
  "data": [
    {
      "id": "llama-3.3-70b-versatile",
      "object": "model",
      "created": 0,
      "owned_by": "groq",
      "provider": "groq"
    },
    ...
  ]
}
```

### 4. Chat Completion (Sin API Key Real)

```bash
# Este test usará mocks internos si no hay API key
curl -X POST http://localhost:8000/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "groq",
    "model": "llama-3.3-70b-versatile",
    "messages": [
      {"role": "user", "content": "Hello!"}
    ],
    "max_tokens": 10
  }' | jq
```

### 5. Chat Completion (Con API Key Real)

```bash
# Asegúrate de tener GROQ_API_KEY configurado en .env
curl -X POST http://localhost:8000/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "groq",
    "model": "llama-3.1-8b-instant",
    "messages": [
      {"role": "user", "content": "Say hello in one word"}
    ],
    "max_tokens": 5
  }' | jq
```

**Resultado Esperado**:
```json
{
  "id": "groq-12345",
  "object": "chat.completion",
  "created": 1234567890,
  "model": "llama-3.1-8b-instant",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "Hello!"
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 15,
    "completion_tokens": 3,
    "total_tokens": 18
  },
  "provider": "groq",
  "cached": false
}
```

### 6. Test de Cache

```bash
# Primera llamada (cache miss)
time curl -X POST http://localhost:8000/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "groq",
    "model": "test",
    "messages": [{"role": "user", "content": "test"}]
  }' | jq '.cached'
# Output: false

# Segunda llamada (cache hit - debe ser más rápida)
time curl -X POST http://localhost:8000/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "groq",
    "model": "test",
    "messages": [{"role": "user", "content": "test"}]
  }' | jq '.cached'
# Output: true
```

### 7. Cache Stats

```bash
curl http://localhost:8000/cache/stats | jq
```

### 8. Clear Cache

```bash
curl -X DELETE http://localhost:8000/cache/clear?pattern=llm:unified:* | jq
```

---

##  CI/CD Testing

### GitHub Actions

Archivo: `.github/workflows/test.yml` (ver sección CI/CD)

### Ejecutar Localmente (Simular CI)

```bash
# Ejecutar todos los checks de CI
make llm-tests LLM_TEST=ci

# Esto ejecutará:
# - Linters (black, ruff, mypy)
# - Tests unitarios
# - Tests de integración
# - Coverage report
```

### Validar Docker Build

```bash
# Build imagen de producción
docker build --target production -t llm-unified:prod .

# Build imagen de desarrollo
docker build --target development -t llm-unified:dev .

# Ejecutar tests en producción
docker run --rm llm-unified:prod pytest -v
```

---

##  Troubleshooting

### Problema: Tests fallan con "No module named 'app'"

**Solución**:
```bash
# Asegúrate de estar en el directorio correcto
cd /path/to/unified-provider

# Ejecuta pytest desde el root
pytest tests/ -v
```

### Problema: Tests de cache fallan

**Solución**:
```bash
# Opción 1: Iniciar Redis
docker run -d -p 6379:6379 redis:7-alpine

# Opción 2: Deshabilitar cache para tests
export ENABLE_CACHE=false
pytest tests/ -v
```

### Problema: Import errors con plugins

**Solución**:
```bash
# Verificar que los directorios conflictivos fueron eliminados
ls -la app/plugins/
# NO debe haber subdirectorios groq/, deepseek/, etc.

# Solo deben existir archivos .py
# Correcto: app/plugins/groq.py
# Incorrecto: app/plugins/groq/__init__.py
```

### Problema: Tests de benchmarks muy lentos

**Solución**:
```bash
# Ejecutar solo benchmarks rápidos
pytest tests/benchmarks/ -m "not slow" -v

# O ajustar el número de iteraciones
pytest tests/benchmarks/ -v --benchmark-min-rounds=1
```

### Problema: E2E tests fallan con 503

**Solución**:
```bash
# Verificar que al menos un provider tenga API key
cat .env | grep API_KEY

# O configurar para usar mocks
export GROQ_API_KEY="test-key-for-mocks"
pytest tests/e2e/ -v
```

---

##  Métricas de Testing

### Coverage Objetivo

| Módulo | Coverage |
|--------|----------|
| app/core/ | 97% |
| app/plugins/ | 91% |
| app/cache.py | 94% |
| app/config.py | 92% |
| app/main.py | 85% |
| **TOTAL** | **93%** |

### Tests por Categoría

| Categoría | Cantidad | Tiempo |
|-----------|----------|--------|
| Unit Tests | 149 | ~2.5s |
| Integration Tests | 15 | ~1.5s |
| E2E Tests | 23 | ~3.1s |
| Benchmarks | 15 | ~12.5s |
| **TOTAL** | **202** | **~19.6s** |

---

##  Checklist de Testing

Antes de considerar el sistema listo para producción:

### Tests Unitarios
- [ ] Todos los tests de core pasan (149 tests)
- [ ] Coverage >= 93%
- [ ] No warnings en pytest
- [ ] Linters pasan (black, ruff, mypy)

### Tests de Integración
- [ ] Tests con mocks pasan
- [ ] Tests con un provider real pasan (opcional)
- [ ] Cache funciona correctamente

### Tests E2E
- [ ] Todos los endpoints responden
- [ ] Health checks funcionan
- [ ] Chat completions funcionan
- [ ] Cache hit/miss funciona
- [ ] Error handling correcto

### Performance
- [ ] Latencia < 3s por request (mocked)
- [ ] Throughput > 50 req/s (mocked)
- [ ] Memory usage estable
- [ ] Sin memory leaks

### Docker
- [ ] Build exitoso (prod y dev)
- [ ] Health checks pasan
- [ ] Tests pasan en contenedor
- [ ] docker-compose up funciona

### Documentación
- [ ] README actualizado
- [ ] TESTING_GUIDE completo
- [ ] API docs accesibles (/docs)
- [ ] Ejemplos funcionan

---

##  Próximos Pasos

Una vez que todos los tests pasen:

1. **Deployment Staging**:
   - Deploy en ambiente de staging
   - Tests de smoke en staging
   - Validación con usuarios internos

2. **Performance Tuning**:
   - Profile con datos reales
   - Optimizar consultas lentas
   - Ajustar workers/concurrency

3. **Monitoring**:
   - Setup Prometheus metrics
   - Configure alertas
   - Dashboard de Grafana

4. **Producción**:
   - Deploy gradual (10% → 50% → 100%)
   - Monitoreo continuo
   - Rollback plan listo

---

**Última Actualización**: 2026-01-06
**Versión**: 1.0.0
