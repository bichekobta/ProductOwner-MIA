# 🔐 Credentials Vault Service

Servicio centralizado para la gestión segura de credenciales de integraciones MCP (Jira, Confluence, GitHub).

## Características

- ✅ Encriptación AES-256-GCM de credenciales
- ✅ Asociación a proyectos y usuarios
- ✅ Resolución dinámica por contexto
- ✅ Auditoría completa de accesos
- ✅ API REST completa

## Variables de Entorno

```env
# Database
VAULT_DATABASE_URL=postgresql://postgres:password@postgres:5432/ia_factory

# Encryption
VAULT_ENCRYPTION_KEY=<32-byte-key-base64>

# Service
VAULT_SERVICE_PORT=8210

# Logging
LOG_LEVEL=INFO
```

## Generar Clave de Encriptación

```bash
python3 -c "import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"
```

## Endpoints Principales

- `POST /v1/credentials` - Crear credencial
- `GET /v1/credentials` - Listar credenciales
- `GET /v1/credentials/{id}` - Obtener credencial
- `PUT /v1/credentials/{id}` - Actualizar credencial
- `DELETE /v1/credentials/{id}` - Eliminar credencial

- `GET /v1/mcp/jira/{project_id}` - Obtener credenciales Jira
- `GET /v1/mcp/confluence/{project_id}` - Obtener credenciales Confluence
- `GET /v1/mcp/github/{project_id}` - Obtener credenciales GitHub
- `GET /v1/mcp/resolve` - Resolver credenciales por contexto

- `GET /v1/audit/credentials/{id}` - Logs de acceso de una credencial
- `GET /v1/audit/access-logs` - Listar todos los logs

## Documentación

Ver `docs/ARCHITECTURE_CREDENTIALS_VAULT.md` para arquitectura completa.

