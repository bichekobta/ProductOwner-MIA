# GUÍA COMPLETA: GESTIÓN DE SECRETOS - AI FACTORY

**Documento técnico para desarrolladores y operadores**  
**Fecha:** Enero 2026  
**Versión:** 1.0  
**Clasificación:** Interno

---

## INTRODUCCIÓN

Este documento describe la implementación de gestión de secretos en **AI Factory** usando **Credentials Vault Service**.

### Qué es Credentials Vault Service

Es un servicio centralizado que almacena y gestiona **credenciales de integraciones externas** (Jira, GitHub, Confluence, etc.) de forma **segura y auditada**.

**Ubicación:** `services/data/credentials-vault-service/`

**Características:**
- Encriptación AES-256-GCM de credenciales
- Auditoría completa de accesos
- API REST para CRUD de credenciales
- Soporte multi-proyecto y multi-usuario
- Resolución dinámica por contexto

---

## ESTRUCTURA DEL PROYECTO

```
services/data/credentials-vault-service/
├── app/
│   ├── main.py                    # Aplicación FastAPI
│   ├── models.py                  # Modelos Pydantic
│   ├── database.py                # Conexión PostgreSQL
│   ├── encryption.py              # Encriptación AES-256-GCM
│   ├── routes/
│   │   ├── credentials.py         # CRUD endpoints
│   │   ├── mcp_configs.py         # Endpoints específicos MCP
│   │   └── audit.py               # Auditoría y logs
│   ├── services/
│   │   ├── vault_service.py       # Lógica de negocio
│   │   └── mcp_resolver.py        # Resolución de credenciales
│   └── __init__.py
├── Dockerfile
├── requirements.txt
└── README.md
```

---

## INSTALACIÓN Y CONFIGURACIÓN

### Paso 1: Variables de Entorno

Crear o actualizar `.env`:

```bash
# Credentials Vault - Database
VAULT_DATABASE_URL=postgresql://postgres:password@postgres:5432/ia_factory

# Credentials Vault - Encryptation
VAULT_ENCRYPTION_KEY=<base64-encoded-32-bytes>

# Credentials Vault - Service
VAULT_SERVICE_PORT=8210
LOG_LEVEL=INFO
```

### Paso 2: Generar Clave de Encriptación

```bash
# Opción 1: Python
python3 -c "import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"

# Opción 2: OpenSSL
openssl rand -base64 32
```

**Ejemplo de salida:**
```
aBcDeFgHiJkLmNoPqRsTuVwXyZaBcDeFgHiJkLmNoPqRs=
```

### Paso 3: Copiar a `.env`

```bash
VAULT_ENCRYPTION_KEY=aBcDeFgHiJkLmNoPqRsTuVwXyZaBcDeFgHiJkLmNoPqRs=
```

### Paso 4: Levantar el servicio

```bash
# Opción A: Con Docker Compose
docker compose up -d credentials-vault-service

# Opción B: Local (desarrollo)
cd services/data/credentials-vault-service
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8210
```

### Paso 5: Verificar que está listo

```bash
curl -s http://localhost:8210/health
# Respuesta esperada:
# {"status":"healthy","service":"credentials-vault","version":"1.0.0"}
```

---

## INICIALIZACIÓN DE SECRETOS

### Make target: `vault-init`

Este script crea secretos iniciales en el Vault para diferentes entornos.

```bash
# Ejecutar (si Vault está corriendo)
make vault-init

# Salida esperada:
# Vault initialization completed
# ...
```

**Lo que crea:**

```
Entorno: development
  - jira-dev-token
  - jira-staging-token
  - github-token-dev
  - openai-api-key-dev
  - gemini-api-key-dev
  - postgres-password
  - redis-password

Entorno: staging
  - jira-staging-token
  - github-token-staging
  (tokens específicos staging)

Entorno: production
  - jira-prod-token
  - github-token-prod
  (tokens específicos production)
```

---

## API REST - ENDPOINTS

### Base URL

```
http://localhost:8210
```

### 1. CREAR CREDENCIAL

**Endpoint:** `POST /v1/credentials`

**Request:**
```json
{
  "name": "Jira Token Dev",
  "credential_type": "jira",
  "description": "Token para desarrollo",
  "url": "https://mycompany.atlassian.net",
  "username": "developer@company.com",
  "api_token": "JIRA_TOKEN_HERE",
  "project_id": "550e8400-e29b-41d4-a716-446655440000",
  "metadata": {
    "environment": "development",
    "owner": "team-dev"
  }
}
```

**Response (201 Created):**
```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "name": "Jira Token Dev",
  "credential_type": "jira",
  "project_id": "550e8400-e29b-41d4-a716-446655440000",
  "description": "Token para desarrollo",
  "is_active": true,
  "created_at": "2026-01-07T15:30:00Z",
  "updated_at": "2026-01-07T15:30:00Z",
  "created_by": null
}
```

**Nota:** El `api_token` NO se devuelve en la respuesta (es encriptado).

---

### 2. LISTAR CREDENCIALES

**Endpoint:** `GET /v1/credentials`

**Query Parameters:**
```
?credential_type=jira
?project_id=550e8400-e29b-41d4-a716-446655440000
?limit=50
?offset=0
```

**Response:**
```json
{
  "total": 12,
  "limit": 50,
  "offset": 0,
  "credentials": [
    {
      "id": "123e4567-e89b-12d3-a456-426614174000",
      "name": "Jira Token Dev",
      "credential_type": "jira",
      "project_id": "550e8400-e29b-41d4-a716-446655440000",
      "is_active": true,
      "created_at": "2026-01-07T15:30:00Z"
    },
    ...
  ]
}
```

---

### 3. OBTENER CREDENCIAL (con valores)

**Endpoint:** `GET /v1/credentials/{id}`

**Response:**
```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "name": "Jira Token Dev",
  "credential_type": "jira",
  "url": "https://mycompany.atlassian.net",
  "username": "developer@company.com",
  "api_token": "JIRA_TOKEN_HERE",
  "project_id": "550e8400-e29b-41d4-a716-446655440000",
  "is_active": true,
  "created_at": "2026-01-07T15:30:00Z",
  "created_by": null
}
```

**IMPORTANTE:** Este endpoint devuelve el token DESENCRIPTADO. Solo use en:
- Autenticación con servicios externos
- Testing/debugging (NO en logs)
- Operaciones administrativas

---

### 4. ACTUALIZAR CREDENCIAL

**Endpoint:** `PUT /v1/credentials/{id}`

**Request:**
```json
{
  "api_token": "NEW_JIRA_TOKEN_HERE",
  "expires_at": "2026-04-07T23:59:59Z"
}
```

**Response:** Credencial actualizada

---

### 5. ELIMINAR CREDENCIAL

**Endpoint:** `DELETE /v1/credentials/{id}`

**Response (204 No Content):**

**Nota:** Es un soft delete (se marca como inactiva, no se elimina del DB)

---

### 6. RESOLVER CREDENCIAL POR PROYECTO

**Endpoint:** `GET /v1/mcp/jira/{project_id}`

Obtiene automáticamente la credencial Jira para un proyecto específico.

**Request:**
```
GET /v1/mcp/jira/550e8400-e29b-41d4-a716-446655440000
```

**Response:**
```json
{
  "id": "123e4567-e89b-12d3-a456-426614174000",
  "name": "Jira Token Dev",
  "url": "https://mycompany.atlassian.net",
  "username": "developer@company.com",
  "api_token": "JIRA_TOKEN_HERE"
}
```

**Variantes:**
```
GET /v1/mcp/github/{project_id}
GET /v1/mcp/confluence/{project_id}
GET /v1/mcp/bitbucket/{project_id}
```

---

### 7. LOGS DE AUDITORÍA

**Endpoint:** `GET /v1/audit/credentials/{credential_id}`

**Query Parameters:**
```
?limit=100
?offset=0
?start_date=2026-01-01T00:00:00Z
?end_date=2026-01-07T23:59:59Z
```

**Response:**
```json
{
  "total": 45,
  "limit": 100,
  "offset": 0,
  "logs": [
    {
      "id": "log-123",
      "credential_id": "cred-456",
      "accessed_by": "user-789",
      "access_type": "READ",
      "accessed_at": "2026-01-07T15:30:00Z",
      "ip_address": "192.168.1.100",
      "user_agent": "Mozilla/5.0...",
      "status": "SUCCESS"
    },
    {
      "id": "log-124",
      "credential_id": "cred-456",
      "accessed_by": "user-999",
      "access_type": "READ",
      "accessed_at": "2026-01-07T16:45:00Z",
      "ip_address": "10.0.0.50",
      "user_agent": "Python-requests/2.31.0",
      "status": "SUCCESS"
    }
  ]
}
```

---

## USO DESDE CÓDIGO

### Desde Python

```python
import requests
import os

VAULT_URL = "http://credentials-vault-service:8210"

# 1. Obtener credencial Jira
def get_jira_credentials(project_id):
    response = requests.get(
        f"{VAULT_URL}/v1/mcp/jira/{project_id}"
    )
    if response.status_code == 200:
        return response.json()
    else:
        raise Exception(f"Failed to get credentials: {response.text}")

# 2. Usar en Jira
from jira import JIRA

creds = get_jira_credentials("my-project-id")
jira = JIRA(
    server=creds["url"],
    basic_auth=(creds["username"], creds["api_token"])
)

# 3. Hacer operaciones
issues = jira.search_issues("project=MY")
```

### Desde Node.js/TypeScript

```typescript
import axios from 'axios';

const VAULT_URL = "http://credentials-vault-service:8210";

async function getGitHubCredentials(projectId: string) {
  const response = await axios.get(
    `${VAULT_URL}/v1/mcp/github/${projectId}`
  );
  return response.data;
}

// Usar en Octokit
import { Octokit } from "@octokit/rest";

const creds = await getGitHubCredentials("my-project-id");
const octokit = new Octokit({
  auth: creds.personal_token
});

const user = await octokit.rest.users.getAuthenticated();
```

### Desde REST API (curl)

```bash
# 1. Obtener credencial
curl -s http://localhost:8210/v1/mcp/jira/project-123 | jq

# 2. Usar token en otra API
JIRA_URL="https://mycompany.atlassian.net"
curl -u "user@company.com:$(curl -s http://localhost:8210/v1/credentials/cred-123 | jq -r .api_token)" \
  "$JIRA_URL/rest/api/3/issue"
```

---

## CICLO DE VIDA DE CREDENCIALES

### Crear → Usar → Rotar → Expirar

```
1. CREATE
   ├─ Encriptar token
   ├─ Guardar en DB
   ├─ Crear log de auditoría
   └─ Status: ACTIVE

2. USE (Acceso frecuente)
   ├─ Desencriptar bajo demanda
   ├─ Validar no expirada
   ├─ Registrar acceso (audit log)
   └─ Retornar a consumidor

3. ROTATE (Manual o automático)
   ├─ Recibir nuevo token
   ├─ Encriptar nuevo
   ├─ Guardar version vieja
   ├─ Marcar como ROTATING
   ├─ Notify integrations
   └─ Esperar 90s antes de purgar vieja

4. EXPIRE
   ├─ Verificar fecha de expiración
   ├─ Marcar como EXPIRED
   ├─ Rechazar acceso
   ├─ Notificar propietario
   └─ Esperar a renovación
```

---

## TIPOS DE CREDENCIALES SOPORTADAS

### 1. Jira Cloud

```json
{
  "credential_type": "jira",
  "url": "https://mycompany.atlassian.net",
  "username": "developer@company.com",
  "api_token": "ATATT3xFfGF1..."  // Personal API token
}
```

**Cómo obtener:**
1. Login a https://id.atlassian.com/manage-profile/security/api-tokens
2. Create API token
3. Copiar token

### 2. Confluence Cloud

```json
{
  "credential_type": "confluence",
  "url": "https://mycompany.atlassian.net",
  "username": "developer@company.com",
  "api_token": "ATATT3xFfGF1..."
}
```

**Mismo token que Jira**

### 3. GitHub Personal Access Token

```json
{
  "credential_type": "github",
  "personal_token": "ghp_..."  // GitHub PAT
}
```

**Cómo obtener:**
1. GitHub Settings → Developer settings → Personal access tokens
2. Generate new token
3. Scopes: repo, gist, workflow
4. Copy token

### 4. GitHub OAuth

```json
{
  "credential_type": "github",
  "oauth_client_id": "Iv1.abc...",
  "oauth_client_secret": "ghcs_...",
  "oauth_access_token": "ghu_...",
  "oauth_scope": "repo,gist"
}
```

### 5. Bitbucket

```json
{
  "credential_type": "bitbucket",
  "url": "https://bitbucket.org",
  "username": "developer@company.com",
  "api_token": "BBr..."
}
```

### 6. Custom

```json
{
  "credential_type": "custom",
  "name": "Custom API",
  "metadata": {
    "api_endpoint": "https://api.custom.com",
    "auth_type": "bearer",
    "token": "custom_token_..."
  }
}
```

---

## ENCRIPTACIÓN: CÓMO FUNCIONA

### Proceso de Encriptación

```
Entrada: "api_token_value"
    │
    ├─ Generar IV (16 bytes random)
    ├─ Generar Salt (random)
    ├─ Usar VAULT_ENCRYPTION_KEY
    │
    ▼ AES-256-GCM Encrypt
    │
    ├─ Plaintext encriptado
    ├─ Authentication Tag generado
    │
    ▼ Concatenar
    │
    ├─ IV (16 bytes)
    ├─ AuthTag (16 bytes)
    ├─ Ciphertext (variable)
    │
    ▼ Base64 Encode
    │
Salida: "gAAAAABln...base64...=="
```

### Almacenamiento en DB

```sql
-- Tabla: credentials

CREATE TABLE credentials (
    id UUID PRIMARY KEY,
    name VARCHAR(255),
    credential_type VARCHAR(50),
    
    -- Campos sensibles ENCRIPTADOS
    url TEXT,                    -- AES-256-GCM encrypted
    username VARCHAR(255),       -- AES-256-GCM encrypted
    api_token TEXT,              -- AES-256-GCM encrypted
    personal_token TEXT,         -- AES-256-GCM encrypted
    oauth_client_secret TEXT,    -- AES-256-GCM encrypted
    
    -- Metadata sin encriptar
    project_id UUID,
    user_id UUID,
    is_active BOOLEAN DEFAULT true,
    expires_at TIMESTAMP,
    
    created_at TIMESTAMP,
    updated_at TIMESTAMP,
    created_by UUID
);

-- Tabla: access_logs

CREATE TABLE access_logs (
    id UUID PRIMARY KEY,
    credential_id UUID REFERENCES credentials(id),
    accessed_by UUID,
    access_type VARCHAR(50),     -- READ, CREATE, UPDATE, DELETE
    accessed_at TIMESTAMP,
    ip_address VARCHAR(45),
    user_agent TEXT,
    status VARCHAR(20),          -- SUCCESS, FAILED, DENIED
    reason TEXT
);
```

### Seguridad del Encriptado

```
Algoritmo: AES-256-GCM (NIST approved)
IV: Único por encriptación (previene ataques de repetición)
Authentication Tag: Detecta modificaciones
Key size: 256 bits (immune to brute force)
Storage: Base64 en DB (readable, no binary)

Lo que NO hacemos:
  - ECB mode (inseguro)
  - Hardcoded keys
  - Same key para todos los secretos
  - Guardar IV junto con clave
```

---

## AUDITORÍA Y SEGURIDAD

### Qué se registra

```
EVENTO                    DETALLES REGISTRADOS
─────────────────────────────────────────────────────
Create Credential         ID, tipo, descripción, project, user
Read Credential           ID, timestamp, IP, usuario
Update Credential         ID, campos modificados, usuario
Delete Credential         ID, razón, usuario
Access Successful         Credential ID, usuario, IP, timestamp
Access Denied             Razón, usuario, IP, timestamp
Encryption Success        Credencial ID, timestamp
Encryption Failed         Error, credencial ID, timestamp
```

### Consultar logs

```bash
# 1. Ver todos los accesos a una credencial
curl -s http://localhost:8210/v1/audit/credentials/cred-123

# 2. Con filtros
curl -s 'http://localhost:8210/v1/audit/credentials/cred-123?limit=50&offset=0&start_date=2026-01-01T00:00:00Z'

# 3. Parsear con jq
curl -s http://localhost:8210/v1/audit/credentials/cred-123 | jq '.logs[] | {accessed_by, accessed_at, status}'
```

### Logs a revisar ante incidente

```bash
# ¿Quién accedió a credencial sensible?
curl -s http://localhost:8210/v1/audit/credentials/cred-123 | jq '.logs[] | select(.access_type=="READ")'

# ¿Cuándo fue modificada?
curl -s http://localhost:8210/v1/audit/credentials/cred-123 | jq '.logs[] | select(.access_type=="UPDATE")'

# ¿Accesos desde IP sospechosa?
curl -s http://localhost:8210/v1/audit/credentials/cred-123 | jq '.logs[] | select(.ip_address=="malicious-ip")'
```

---

## TROUBLESHOOTING

### Error: "VAULT_ENCRYPTION_KEY not set"

```bash
# Solución: Configurar en .env
echo "VAULT_ENCRYPTION_KEY=$(python3 -c 'import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())')" >> .env

# Reiniciar servicio
docker-compose restart credentials-vault-service
```

### Error: "Database connection failed"

```bash
# Verificar PostgreSQL está corriendo
docker-compose ps postgres

# Verificar VAULT_DATABASE_URL en .env
grep VAULT_DATABASE_URL .env

# Conectar directamente
psql postgresql://postgres:password@postgres:5432/ia_factory
```

### Error: "Invalid base64 key"

```bash
# La clave debe ser base64 válida
python3 -c "
import base64
try:
    key = base64.b64decode('tu_clave_aqui', validate=True)
    print(f'✓ Válido: {len(key)} bytes')
except:
    print('❌ Inválido')
"
```

### Error: "Credential not found or access denied"

```bash
# 1. Verificar que la credencial existe
curl -s http://localhost:8210/v1/credentials | jq '.credentials[] | select(.id=="cred-123")'

# 2. Verificar permisos del usuario
curl -s http://localhost:8210/v1/credentials/cred-123

# 3. Verificar logs
curl -s http://localhost:8210/v1/audit/credentials/cred-123
```

---

## PROCEDIMIENTOS OPERATIVOS

### Procedimiento: Crear nueva credencial Jira

```bash
#!/bin/bash

VAULT_URL="http://localhost:8210"
PROJECT_ID="550e8400-e29b-41d4-a716-446655440000"

# 1. Obtener token Jira
echo "Ingrese Jira API Token:"
read JIRA_TOKEN

# 2. Crear credencial
curl -X POST $VAULT_URL/v1/credentials \
  -H "Content-Type: application/json" \
  -d "{
    \"name\": \"Jira Prod\",
    \"credential_type\": \"jira\",
    \"url\": \"https://mycompany.atlassian.net\",
    \"username\": \"robot@company.com\",
    \"api_token\": \"$JIRA_TOKEN\",
    \"project_id\": \"$PROJECT_ID\",
    \"description\": \"Credencial para integraciones Jira - Producción\"
  }" | jq

echo "Credencial creada exitosamente"
```

### Procedimiento: Rotar credencial

```bash
#!/bin/bash

VAULT_URL="http://localhost:8210"
CRED_ID="123e4567-e89b-12d3-a456-426614174000"

# 1. Obtener credencial actual
echo "Obteniendo credencial actual..."
CURRENT=$(curl -s $VAULT_URL/v1/credentials/$CRED_ID)
echo $CURRENT | jq '.name'

# 2. Generar nuevo token en servicio externo (Jira, GitHub, etc.)
echo "Genere nuevo token en el servicio externo"
echo "Ingrese nuevo token:"
read NEW_TOKEN

# 3. Actualizar en Vault
curl -X PUT $VAULT_URL/v1/credentials/$CRED_ID \
  -H "Content-Type: application/json" \
  -d "{
    \"api_token\": \"$NEW_TOKEN\",
    \"expires_at\": \"$(date -u -d '+90 days' +%Y-%m-%dT%H:%M:%SZ)\"
  }" | jq

# 4. Verificar en el servicio que funciona
echo "Pruebe el nuevo token en el servicio externo"
echo "Si funciona, elimine el token viejo del servicio externo"

echo "Rotación completada"
```

### Procedimiento: Auditar accesos

```bash
#!/bin/bash

VAULT_URL="http://localhost:8210"
CRED_ID="123e4567-e89b-12d3-a456-426614174000"

# 1. Obtener últimos 10 accesos
curl -s "$VAULT_URL/v1/audit/credentials/$CRED_ID?limit=10" | jq '.logs[] | {
  accessed_at,
  accessed_by,
  access_type,
  status,
  ip_address
}'

# 2. Filtrar por tipo de acceso
curl -s "$VAULT_URL/v1/audit/credentials/$CRED_ID" | jq '.logs[] | select(.access_type=="READ")'

# 3. Detectar accesos desde IPs inusuales
curl -s "$VAULT_URL/v1/audit/credentials/$CRED_ID" | jq '.logs[] | {ip_address} | unique'
```

---

## CHECKLIST DE SEGURIDAD

**Antes de poner en producción:**

- [ ] VAULT_ENCRYPTION_KEY está configurada
- [ ] VAULT_ENCRYPTION_KEY es única por entorno
- [ ] PostgreSQL backup está configurado
- [ ] Logs de auditoría se respaldan
- [ ] Acceso a /v1/credentials requiere autenticación
- [ ] TLS/HTTPS está habilitado en producción
- [ ] IP whitelisting configurado
- [ ] Alertas para accesos sospechosos
- [ ] Procedimiento de rotación de claves establecido
- [ ] Incident response plan en lugar

**Mensualmente:**

- [ ] Revisar logs de auditoría
- [ ] Validar que credenciales no expiradas
- [ ] Verificar integridad de encriptación
- [ ] Backup de credenciales probado

**Anualmente:**

- [ ] Pentest de Vault
- [ ] Audit de cumplimiento
- [ ] Actualizar procedimientos

---

## SOPORTE Y CONTACTO

**Reportar problemas:**
- Email: security@company.com
- Slack: #vault-support
- Jira: Project "VAULT"

**Documentación relacionada:**
- `/docs/SECURITY_ARCHITECTURE.md` - Arquitectura general
- `/services/data/credentials-vault-service/README.md` - README técnico
- `make vault-init` - Initializer target

---

**Última actualización:** Enero 7, 2026  
**Próxima revisión:** Abril 7, 2026  
**Mantener actualizado:** Semestralmente o cuando haya cambios significativos
