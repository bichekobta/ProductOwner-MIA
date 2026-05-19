# IA-Factory Developer Agent

Microservicio FastAPI que encapsula el agente "developer" de IA-Factory. La lógica está orquestada con LangGraph y delega la generación de código en Codex CLI (OpenAI).

Además consulta contexto semántico en Qdrant y almacena artefactos en el workspace montado.

## Requisitos de entorno

Los valores se cargan desde variables de entorno; el `docker-compose.yml` del proyecto ya define las principales. Revísalas antes de levantar el contenedor:

### Variables Comunes

- `OPENAI_API_KEY` – clave para embeddings (usada por `OpenAIEmbedder`) y Codex CLI.
- `EMBEDDING_MODEL` – modelo de embeddings (p. ej. `text-embedding-3-small`).
- `QDRANT_URL`, `QDRANT_COLLECTION`, `QDRANT_VECTOR_NAME`, `QDRANT_TOP_K` – configuración del contexto vectorial. `QDRANT_API_KEY` es opcional.
- `WORKSPACE_DIR` – ruta dentro del contenedor donde se montará el repo que el MCP editará (en compose se mapea `${WORKSPACE_HOST_DIR}` → `/workspace`).
- `FEATURE_JIRA`, `FEATURE_DOCS`, `FEATURE_BITBUCKET`, `FEATURE_GITHUB` – flags que cambian el comportamiento del agente; si no se envían en la petición se leen del entorno.

### Variables para Codex CLI (OpenAI)

- `CODEX_SANDBOX` – modo sandbox (default: `danger-full-access`, opciones: `read-only`, `workspace-write`, `danger-full-access`)
- `CODEX_APPROVAL_POLICY` – política de aprobación (`never`, `auto`, `always`)
- `CODEX_MODEL` *(opcional)* – modelo específico a usar
- `CODEX_EXEC_TIMEOUT` *(opcional)* – timeout en segundos para `codex exec` (default 300)

## Puesta en marcha rápida

```bash
docker compose build developer-agent
docker compose up -d developer-agent qdrant
```

El servicio expone `/v1/run` en el puerto interno **8104** (ver `docker-compose.yml`). Normalmente se invoca a través del orquestador, pero se puede llamar directamente desde el host, p. ej. `http://localhost:8104/v1/run`.

## Contrato HTTP

### Endpoint

`POST /v1/run`

### Request `AgentRunInput`

```json
{
  "session_id": "abc123",
  "goal": "Implementar endpoint GET /healthz en el servicio X",
  "constraints": ["Añadir pruebas unitarias", "Código en español"],
  "mcp_provider": "codex",
  "qdrant": {
    "url": "http://qdrant:6333",
    "collection": "ia_factory_context",
    "vector_name": "default",
    "top_k": 6
  },
  "feature_flags": {
    "jira": false,
    "docs": true,
    "bitbucket": false,
    "github": false
  },
  "project_id": "proj-123",
  "project_name": "My Project",
  "minio_bucket": "proj-proj-123"
}
```

Notas:
- `session_id` – requerido para autenticación (Fase 7)
- `mcp_provider` – `"codex"` (default) – usa OpenAI Codex CLI
- Los campos dentro de `qdrant` pueden omitirse si ya están definidos por variable de entorno.
- `feature_flags` es opcional; cualquier flag faltante se resuelve desde el entorno (`FEATURE_*`).

### Response `AgentRunOutput`

```json
{
  "success": true,
  "summary": "Codex run completed",
  "artifacts": {
    "diff_patch": "/workspace/.artifacts/diff.patch",
    "files_changed": ["app/api.py"],
    "codex_events": "/workspace/.artifacts/codex_exec.jsonl"
  },
  "logs": {
    "planner": "planned 2 tasks",
    "coder": "Codex run completed"
  }
}
```

El contenido concreto depende de `codex exec`; los artefactos se generan en el directorio `.artifacts` del workspace montado.

## Flujo LangGraph (Actualizado - Fase 6)

El agente usa un `StateGraph` optimizado con 5 nodos principales:

**Flow:** START → retriever → **composer** → coder → **validator** → finalizer → END

### Nodos Activos:

1. **retriever** – Obtiene contexto multi-fuente:
   - Qdrant: Top 25 chunks semánticos (aumentado de 12)
   - Jira: Hasta 200 tareas del proyecto
   - Confluence: Hasta 100 documentos técnicos
   - MinIO: Top 25 artifacts con priorización de docs de arquitectura/requerimientos

2. **composer** (NUEVO - Fase 5) – Transforma contexto en plan detallado:
   - Consolida TODO el contexto en un plan de desarrollo comprehensivo
   - Genera FILE BLUEPRINT con 15-35 archivos (eliminado límite artificial de 8-12)
   - Incluye acceptance criteria, stack técnico, y fase de implementación
   - Modelo: DeepSeek Chat (rápido y económico para planning)

3. **coder** – Genera código completo basado en plan del composer:
   - Provider único: Codex CLI
   - Incluye checklist obligatorio de 15 puntos de validación
   - Instrucciones detalladas para crear archivos con Python (evita truncamiento)
   - Genera Docker, scripts run.sh/run.bat, y documentación completa

4. **validator** (NUEVO - Fase 6) – Valida completitud del código generado:
   - Extrae lista de archivos esperados del plan de composer
   - Verifica existencia de cada archivo en el workspace
   - Categoriza archivos faltantes (críticos vs opcionales)
   - Calcula porcentaje de completitud (threshold: 85%)
   - Genera métricas de validación en artifacts
   - **Próxima fase**: Recuperación automática de archivos faltantes

5. **finalizer** – Finaliza y publica el código:
   - Integración con VCS (GitHub o Bitbucket)
   - Crea branch, commit, y opcionalmente pull request
   - Sube workspace a MinIO como backup
   - Genera snapshot del workspace final
   - Limpia workspace después de push exitoso

### Mejoras de Rendimiento (Fase 6):

-  **max_tokens aumentado:** 4096 → 16000 tokens (permite archivos más largos)
-  **Context retrieval mejorado:** 22 → 50 documentos con priorización inteligente
-  **Scope completo:** Plan incluye TODOS los módulos necesarios para MVP funcional
-  **Validación automática:** Detector de archivos faltantes con métricas de completitud

El `runner` injerta el estado inicial y usa `graph.invoke()` con un `thread_id` único por ejecución.

## Verificación y depuración

- **Logs**: revisar `docker logs ia-factory-developer-agent` o los archivos `.artifacts/codex_exec.jsonl` para ver eventos detallados.
- **Workspace**: el container monta `${WORKSPACE_HOST_DIR}` → `/workspace`; revisa `.artifacts/diff.patch`, `files_changed.json`, etc.
- **Contexto vectorial**: valida llamadas a Qdrant con `curl` o el script `scripts/qdrant_cli.py`.

Ejemplo rápido de scroll en Qdrant (usa top_k de la petición):

```bash
curl -s -X POST http://localhost:6333/collections/ia_factory_context/points/search \
  -H 'Content-Type: application/json' \
  -d '{
        "vector": [/* embedding */],
        "limit": 5,
        "with_payload": true
      }'
```

## Integración con MCP Providers

### Codex CLI (OpenAI)

El adaptador `mcp_adapters.call_codex_via_mcp` ejecuta `codex exec` con `--json`. La salida se almacena en `codex_exec.jsonl` y se parsea para obtener comandos ejecutados, logs y event stream.

Comando ejecutado:
```bash
codex exec --skip-git-repo-check --json -C /workspace -s danger-full-access -c 'ask_for_approval="never"' -m <model> -
```

## Salud

`GET /healthz` responde `{ "status": "ok" }` y permite chequeos de readiness/liveness.

## Testing

El developer-agent incluye una suite completa de tests unitarios e integración usando pytest.

### Estructura de Tests

```
tests/
├── unit/                        # Tests unitarios
│   ├── test_code_documentation.py
│   ├── test_plan_documentation.py
│   ├── test_email_templates.py
│   ├── test_composer_prompt.py
│   └── test_graph_utils.py
├── integration/                 # Tests de integración
│   └── test_documentation_workflow.py
├── conftest.py                  # Fixtures compartidos
├── README.md                    # Documentación de testing
└── EXAMPLES.md                  # Ejemplos prácticos
```

### Ejecutar Tests

```bash
# Ejecutar todos los tests dentro del contenedor
docker compose exec developer-agent pytest

# Ejecutar con verbose y cobertura
docker compose exec developer-agent pytest -v --cov=app --cov-report=term

# Ejecutar solo tests unitarios
docker compose exec developer-agent pytest -m unit

# Ejecutar solo tests de integración
docker compose exec developer-agent pytest -m integration

# Ejecutar tests específicos
docker compose exec developer-agent pytest tests/unit/test_code_documentation.py -v

# Make targets (repo root)
make dev-agent-tests                          # All tests (container)
make dev-agent-tests DEV_AGENT_TEST_ARGS="-m unit -v"
make dev-agent-tests DEV_AGENT_TEST_ARGS="tests/unit/test_email_templates.py -v"
```

### Cobertura de Tests

Los tests cubren:
- ✅ **Documentation Builders** - Generación de documentación de código y plan
- ✅ **Email Templates** - Templates de emails de inicio y éxito
- ✅ **Prompt Builders** - Construcción de prompts para LLM composer
- ✅ **Graph Utilities** - Funciones utilitarias del grafo
- ✅ **Integration Workflows** - Flujos completos de documentación

### Documentación Adicional

- [tests/README.md](tests/README.md) - Guía completa de testing con ejemplos y mejores prácticas
- [tests/EXAMPLES.md](tests/EXAMPLES.md) - Ejemplos prácticos de tests para cada componente

### English Documentation

- [OBSERVABILITY.md](OBSERVABILITY.md) - Metrics, node timings, and external call instrumentation
- [TESTING_STRATEGY.md](TESTING_STRATEGY.md) - Test design and execution guidance
- [BENCHMARKS.md](BENCHMARKS.md) - Benchmark execution and reporting
- [RESULTS_ANALYSIS.md](RESULTS_ANALYSIS.md) - Interpreting benchmark results

---

Para pruebas end-to-end, levanta también el Agent Orchestrator y el Context Manager; ellos completan el circuito de llamadas con Qdrant y con el repositorio montado.
