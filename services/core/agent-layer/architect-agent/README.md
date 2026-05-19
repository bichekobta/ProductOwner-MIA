# IA-Factory Architect Agent

Servicio FastAPI que ejecuta el agente de arquitectura basado en LangGraph. Orquesta una conversación humano-en-el-loop, genera artefactos Markdown con propuestas arquitectónicas y los persiste en Postgres, MinIO y Qdrant.

## Requisitos de Entorno

Los contenedores incluidos en `docker-compose.yml` resuelven las dependencias. Asegúrate de definir (por ejemplo en `.env`) las siguientes variables:

- `OPENAI_API_KEY` – clave para el proveedor de LLM/embeddings.
- `EMBEDDING_MODEL` – modelo de embeddings (p.ej. `text-embedding-3-small`).
- `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`, `MINIO_SECURE` – credenciales compartidas con el storage-service.
- `QDRANT_URL`, `QDRANT_API_KEY`, `QDRANT_COLLECTION` – datos de conexión a Qdrant.
- `ARCHITECT_DATABASE_URL` *(opcional)* – si no se especifica se usa la misma URL que el storage-service (`postgresql+psycopg2://postgres:postgres@postgres:5432/ia_factory`).

El servicio expone `8200/tcp` al host para facilitar pruebas manuales.

## Arranque con Docker Compose

```bash
docker compose build architect-agent
docker compose up -d architect-agent postgres minio qdrant
```

> Consejo: normalmente se levanta toda la pila (`docker compose up -d`) para habilitar al orquestador, pero los comandos anteriores son suficientes para pruebas unitarias del agente.

## Endpoint Principal

- `POST /v1/execute`

### Payload `AgentExecutionRequest`

```jsonc
{
  "prompt": "Describe la arquitectura...",   // mensaje del humano (obligatorio)
  "session_id": "uuid",                      // reutilizar para iteraciones, opcional en la 1ª llamada
  "project": {
    "id": "proj-iafactory",                 // obligatorio en la primera llamada
    "name": "IA-Factory MVP",
    "summary": "Plataforma de agentes IA",
    "constraints": ["Responder en español"],
    "non_functional_requirements": ["Disponibilidad 99.9%"],
    "tech_preferences": ["Python", "FastAPI"],
    "stakeholders": ["Arquitectos", "DevOps"],
    "minio_bucket": "proj-iafactory"
  },
  "history": [],                              // mensajes previos del cliente (opcional)
  "feedback": [
    {"author": "Arquitecto líder", "comment": "Agregar redundancia"}
  ],
  "references": [
    {"title": "ADR-001", "summary": "Stack base", "uri": "s3://.../adr.md"}
  ]
}
```

### Respuesta `AgentExecutionResponse`

Devuelve `session_id` (usar en iteraciones), `document` con la ruta del Markdown en MinIO, resúmenes y los `qdrant_point_ids` creados. Ejemplo rápido:

```bash
curl -X POST http://localhost:8200/v1/execute \
  -H 'Content-Type: application/json' \
  -d '{
        "prompt": "Diseña la arquitectura inicial del IA-Factory MVP orientada a microservicios.",
        "session_id": null,
        "project": {
          "id": "proj-iafactory",
          "name": "IA-Factory MVP",
          "summary": "Plataforma de agentes IA orquestados",
          "constraints": ["Responder en español"],
          "non_functional_requirements": ["Disponibilidad 99.9%"],
          "tech_preferences": ["Python", "FastAPI", "PostgreSQL"],
          "stakeholders": ["Arquitectos", "DevOps"],
          "minio_bucket": "proj-iafactory"
        }
      }'
```

Reutiliza el `session_id` retornado para enviar feedback y generar nuevas versiones:

```bash
curl -X POST http://localhost:8200/v1/execute \
  -H 'Content-Type: application/json' \
  -d '{
        "prompt": "Integra redundancia activa-activa para Qdrant y detalla plan de observabilidad.",
        "session_id": "<session_uuid_anterior>",
        "project": {"id": "proj-iafactory"},
        "feedback": [
          { "author": "Arquitecto líder", "comment": "Replicar Qdrant entre zonas." },
          { "author": "DevOps", "comment": "Especifica métricas/logs/trazas." }
        ]
      }'
```

## Verificación de Persistencia

### Postgres

```bash
docker compose exec postgres psql -U postgres -d ia_factory \
  -c "SELECT version, title, storage_bucket, storage_key FROM architect_documents ORDER BY created_at DESC LIMIT 5;"

docker compose exec postgres psql -U postgres -d ia_factory \
  -c "SELECT role, content FROM architect_messages WHERE session_id = '<session_uuid>' ORDER BY created_at;"
```

### MinIO

```bash
docker run --rm --network ai-factory_default \
  -e MC_HOST_local="http://$MINIO_ACCESS_KEY:$MINIO_SECRET_KEY@minio:9000" \
  minio/mc ls local/<bucket_del_proyecto>/designs/<project_id>/session-<session_uuid>/
```

### Qdrant

```bash
curl -s -X POST http://localhost:6333/collections/architect_docs/points/scroll \
  -H 'Content-Type: application/json' \
  -d '{
        "filter": {"must": [{"key": "document_id", "match": {"value": "<document_uuid>"}}]},
        "limit": 10
      }'
```

## Notas de Diseño

- El flujo LangGraph consta de nodos `bootstrap`, `prepare_prompt`, `generate_content`, `persist_outputs` y `compose_response`.
- Cada iteración guarda mensajes y embeddings en Postgres (`architect_messages`, `architect_message_embeddings`), sube la versión Markdown a MinIO y registra los chunks embebidos en Qdrant para futuras recuperaciones.
- El agente admite múltiples buckets: si el payload trae `project.minio_bucket` se usa ese valor, en caso contrario aplica el bucket por defecto (`ARCHITECT_MINIO_BUCKET`).
