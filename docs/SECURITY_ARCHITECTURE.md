# ARQUITECTURA DE SEGURIDAD - AI FACTORY

**Última actualización:** Enero 2026  
**Versión:** 2.0  
**Estado:** Implementado

---

## Tabla de Contenidos

1. [Visión General](#visión-general)
2. [Pilares de Seguridad](#pilares-de-seguridad)
3. [Componentes de Seguridad](#componentes-de-seguridad)
4. [Gestión de Secretos](#gestión-de-secretos)
5. [Flujos de Datos Seguros](#flujos-de-datos-seguros)
6. [Controles de Acceso](#controles-de-acceso)
7. [Encriptación](#encriptación)
8. [Auditoría y Logging](#auditoría-y-logging)
9. [Cumplimiento Normativo](#cumplimiento-normativo)
10. [Matriz de Amenazas](#matriz-de-amenazas)

---

## Visión General

El sistema **AI Factory** implementa una arquitectura de seguridad **multi-capas** con énfasis en:

- Confidencialidad - Datos sensibles encriptados en reposo y en tránsito
- Integridad - Validación de datos y auditoría completa
- Disponibilidad - Redundancia y recuperación ante desastres
- No repudio - Logs de auditoría inmutables

### Principios Clave

```
PRINCIPIOS DE SEGURIDAD AI FACTORY

1. Zero Trust Architecture
   - Verificar todo, asumir el peor caso
   - Autenticación obligatoria

2. Defense in Depth
   - Múltiples capas de protección
   - Aislamiento de componentes

3. Least Privilege
   - Permisos mínimos necesarios
   - Revocación granular

4. Encryption Everywhere
   - Datos en reposo: AES-256-GCM
   - Datos en tránsito: TLS 1.3+
```

---

## Pilares de Seguridad

### 1. Autenticación

```yaml
Servicios API:
  - REST API: JWT tokens con expiration
  - MCP Hub: Bearer tokens
  - Orchestrator: Service-to-service authentication

Integraciones Externas:
  - Jira: OAuth 2.0 + API tokens
  - Confluence: OAuth 2.0 + API tokens
  - GitHub: Personal Access Tokens (PAT)
  - Gemini/OpenAI: API keys rotadas

Base de Datos:
  - PostgreSQL: Credenciales encriptadas
  - Redis: Password + SSL/TLS
```

### 2. Autorización

```yaml
Niveles de Acceso:
  - Admin: Acceso completo + auditoría
  - Operator: Gestión operativa
  - Developer: Lectura/escritura en proyecto
  - Viewer: Solo lectura

Control por Contexto:
  - Por proyecto (project_id)
  - Por usuario (user_id)
  - Por servicio (service_account)
  - Por entorno (dev/staging/prod)
```

### 3. Encriptación

```yaml
En Reposo:
  - Credenciales: AES-256-GCM
  - Base de datos: Transparent Data Encryption (PostgreSQL)
  - Archivos: AES-256

En Tránsito:
  - APIs: TLS 1.3 (HTTPS)
  - Service-to-service: mTLS
  - Redis: TLS + password
```

### 4. Auditoría

```yaml
Qué se registra:
  - Acceso a credenciales (quién, cuándo, dónde)
  - Cambios en configuración
  - Intentos fallidos de autenticación
  - Rotación de secretos
  - Cambios de permisos

Retención:
  - 90 días: logs calientes (accesibles)
  - 1 año: archivo frío (por cumplimiento)
  - Inmutable: no se pueden borrar/modificar
```

---

## Componentes de Seguridad

### Arquitectura de Componentes

```
FRONTEND (HTTPS)
(Port 3000)
       |
   ____|____
  |         |
REST API    Orchestrator    MCP Hub
(8000)      (8100)          (8001)
JWT Auth    Service Auth    Bearer Token
       |         |              |
       |_________|______________|
               |
   CREDENTIALS VAULT SERVICE
   (Port 8210)
   
   - Encryption Layer (AES-256-GCM)
   - Audit Logger (Immutable Logs)
   
               |
          POSTGRESQL DB
          (Encrypted Creds)
          (Port 5432)
```

### 1. Credentials Vault Service

**Responsabilidad:** Gestión centralizada de todas las credenciales

```
Ubicación: services/data/credentials-vault-service

Características:
- Encriptación AES-256-GCM de credenciales
- Almacenamiento en PostgreSQL
- Auditoría de accesos
- Rotación de secretos
- Resolución por contexto (proyecto/usuario/servicio)
- API REST completa

Tipos de credenciales soportadas:
  - Jira (URL + username + api_token)
  - Confluence (URL + oauth tokens)
  - GitHub (personal_token o oauth)
  - Bitbucket (api_token)
  - Custom (metadata adicional)
```

**Endpoints principales:**

```
POST   /v1/credentials           - Crear credencial
GET    /v1/credentials           - Listar credenciales
GET    /v1/credentials/{id}      - Obtener credencial
PUT    /v1/credentials/{id}      - Actualizar
DELETE /v1/credentials/{id}      - Eliminar (soft delete)

GET    /v1/mcp/jira/{project}    - Obtener creds Jira por proyecto
GET    /v1/mcp/github/{project}  - Obtener creds GitHub
GET    /v1/mcp/resolve           - Resolver dinámicamente

GET    /v1/audit/credentials/{id} - Logs de acceso
GET    /v1/audit/access-logs     - Todos los logs
```

### 2. Encriptación (AES-256-GCM)

**Ubicación:** `services/data/credentials-vault-service/app/encryption.py`

```
ENCRYPTION/DECRYPTION FLOW

Entrada: "api_token_value"
    |
    ├─ Generar IV (16 bytes)
    ├─ Salt (random)
    |
    ▼
  AES-256-GCM Encrypt
    |
    ├─ Ciphertext encriptado
    ├─ Authentication Tag generado
    |
    ▼
  Concatenar IV + Tag + Ciphertext
    |
    ▼
  Base64 encode
    |
Salida: base64(IV + AuthTag + Ciphertext)
```

**Parámetros de encriptación:**

```yaml
Algorithm: AES-256-GCM
  - Key size: 256 bits (32 bytes)
  - IV size: 128 bits (16 bytes) - generado aleatoriamente
  - Tag size: 128 bits (16 bytes) - AEAD authentication

Key Generation:
  - Base64 desde variable de entorno: VAULT_ENCRYPTION_KEY
  - Si no es válida, derivar de SHA256(VAULT_ENCRYPTION_KEY)
  - Mínimo 32 bytes requeridos

Storage Format:
  base64(IV || AuthenticationTag || Ciphertext)
  - Permite IV único por encriptación
  - Previene ataques de repetición
```

**Generación de clave segura:**

```bash
# Generar nueva clave de 32 bytes
python3 -c "import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"

# Resultado ejemplo:
# aBcDeFgHiJkLmNoPqRsTuVwXyZaBcDeFgHiJkLmNoPqRs=

# Guardar en:
# .env: VAULT_ENCRYPTION_KEY=aBcDeFgHiJkLmNoPqRsTuVwXyZaBcDeFgHiJkLmNoPqRs=
# docker-compose.yml: environment variable
```

### 3. Auditoría y Logging

**Tabla: `access_logs`**

```sql
CREATE TABLE access_logs (
    id UUID PRIMARY KEY,
    credential_id UUID REFERENCES credentials(id),
    accessed_by UUID,              -- Usuario o servicio
    access_type VARCHAR(50),       -- 'READ', 'CREATE', 'UPDATE', 'DELETE'
    accessed_at TIMESTAMP,
    ip_address VARCHAR(45),        -- IPv4 o IPv6
    user_agent TEXT,
    status VARCHAR(20),            -- 'SUCCESS', 'FAILED', 'DENIED'
    reason TEXT,                   -- Motivo de fallo si aplica
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_access_logs_credential_id ON access_logs(credential_id);
CREATE INDEX idx_access_logs_accessed_at ON access_logs(accessed_at);
```

**Qué se registra:**

```
EVENTO                          QUIÉN              QUÉ SE REGISTRA
────────────────────────────────────────────────────────────────────
Crear credencial               Usuario/Servicio   ID, tipo, descripción
Leer credencial                Usuario/Servicio   ID, timestamp, IP
Actualizar credencial          Usuario/Servicio   ID, campos modificados
Eliminar credencial            Usuario/Servicio   ID, razón de eliminación
Rotar secreto                  Automático         Credencial, nueva fecha
Acceso denegado                Usuario/Servicio   Razón, fecha, IP
```

---

## Gestión de Secretos

### Ciclo de Vida de Credenciales

```
CREATE          ACTIVE          ROTATING       ROTATED
  |              |               |              |
  |______________|_______________|______________|
                              |
                           EXPIRE
                           (SOFT)
                           DELETE
```

### Tipos de Secretos

#### 1. API Tokens / Personal Access Tokens

```yaml
Jira:
  - URL: https://jira.atlassian.net
  - Username: developer@company.com
  - API Token: encriptado

GitHub:
  - Personal Access Token (PAT)
  - Scopes: repo, gist, workflow
  - Expiration: configurado por usuario

Gemini/OpenAI:
  - API Key: encriptado
  - Model: gpt-4, gemini-pro, etc.
  - Rate limits: trackeados
```

#### 2. OAuth Credentials

```yaml
Confluence Cloud:
  - Client ID
  - Client Secret (encriptado)
  - Cloud ID (instance specific)
  - Access Token (short-lived)
  - Refresh Token (encriptado)

GitHub OAuth:
  - Client ID
  - Client Secret (encriptado)
  - Authorization Code
  - Access Token
```

#### 3. Database Credentials

```yaml
PostgreSQL:
  - Username: encriptado
  - Password: encriptado
  - Host/Port
  - Database name
  - SSL: enabled

Redis:
  - Password: encriptado
  - Host/Port
  - SSL: enabled
```

---

## Flujos de Datos Seguros

### Flujo 1: Crear Credencial

```
Developer
(HTTPS)
   |
   | POST /v1/credentials (JWT)
   | {name, type, token, ...}
   |
   ▼
REST API (8000)
- Validar JWT
- Rate limiting
- Input validation
   |
   | RPC call
   ▼
Vault Service (8210)
- Validar permisos
- Encriptar con AES-256
- Guardar en DB
- Registrar audit
   |
   | SQL INSERT
   ▼
PostgreSQL
- Encrypted credential
- Access log entry
```

### Flujo 2: Usar Credencial (MCP)

```
Orchestrator (Service Account)
(8100)
   |
   | GET /v1/mcp/jira/{project}
   | (service token)
   ▼
Vault Service (8210)
- Verificar servicio
- Verificar proyecto
- Cargar credencial
- DESENCRIPTAR token
- Registrar acceso
   |
   | SQL SELECT
   ▼
PostgreSQL
- Fetch encrypted cred
- Fetch decrypt key
   |
   ▼
Vault Service
(Retorna en memoria)
(Log de acceso guardado)
   |
   | Credencial (temporal)
   ▼
Orchestrator
- Usa para auth en Jira
- Descarta en memoria
- NO guarda en logs
```

### Flujo 3: Rotar Secreto

```
Admin (Manual)
   |
   | PUT /v1/credentials/{id}
   | {new_token}
   ▼
Vault Service (8210)
- Validar admin
- Encriptar nuevo token
- Guardar versión vieja
- Marcar como ROTATING
   |
   | SQL UPDATE + INSERT
   ▼
PostgreSQL
- credentials table
- credential_history
- access_logs
   |
   | 90 segundos después
   ▼
Scheduler (Background)
- Marcar viejo = EXPIRED
- Notificar cambio
```

---

## Controles de Acceso

### Control Basado en Roles (RBAC)

```yaml
Admin:
  - Crear/actualizar/eliminar credenciales
  - Ver todos los accesos de auditoría
  - Rotar secretos
  - Cambiar permisos
  - Ver configuración global

Operator:
  - Crear/actualizar credenciales
  - Ver accesos de su proyecto
  - Solicitar rotación (requiere approval)
  - Ver solo sus proyectos

Developer:
  - Crear credenciales personales
  - Ver solo sus credenciales
  - Ver sus accesos
  - NO puede ver otros desarrolladores

Viewer:
  - Solo lectura
  - Ver metadata (sin valores secretos)
  - Ver logs públicos
```

### Control Basado en Contexto (CBAC)

```
Dimensiones de contexto:

Project ID             User ID              Service Account
──────────────         ────────────         ───────────────
proyecto-001           user-abc123          orchestrator
proyecto-002           user-def456          rest-api
proyecto-003           admin-xyz789         mcp-hub

Regla de acceso:
user-abc123 PUEDE acceder a credenciales
   SOLO SI:
   - credential.project_id == proyecto-001
   - credential.user_id == null O credential.user_id == user-abc123
   - credential.is_active == true
   - credential.expires_at > now() O null
```

---

## Encriptación - Detalles Técnicos

### Key Derivation

```
VAULT_ENCRYPTION_KEY (ambiente)
        |
        | Base64 decode
        ▼
32 bytes (256 bits)
        |
        | Used directly para AES-256
        ▼
Encryption Key

Cada credencial:
    ├─ IV (16 bytes): generado aleatoriamente
    ├─ Plaintext: valor del secreto
    ├─ Key: VAULT_ENCRYPTION_KEY
    └─ Auth: AES-256-GCM tag
         |
         ▼
    Ciphertext encriptado + Tag
         |
         | Concatenar IV + Tag + Ciphertext
         ▼
    Base64 encode
         |
         ▼
    Guardar en DB
```

### Seguridad de la Clave

```
INSEGURO:
  - Clave hardcodeada en código
  - Clave = contraseña simple
  - Misma clave en dev/staging/prod
  - Clave guardada en logs

SEGURO:
  - Clave en variable de entorno (VAULT_ENCRYPTION_KEY)
  - Clave generada con cryptography library
  - Clave distinta por entorno
  - Clave rotada cada 90 días (procedimiento manual)
  - Clave NUNCA en logs
  - Clave protegida en secrets manager (HashiCorp, AWS KMS, etc.)
```

### Validación de Integridad

```
AES-256-GCM proporciona:

1. CONFIDENTIALITY (secreto no se puede leer)
   - AES-256 encryption

2. INTEGRITY (no se puede modificar sin detectar)
   - GHASH authentication tag
   - Falla la desencriptación si está modificado

3. AUTHENTICITY (viene del Vault, no de atacante)
   - Mismo tag + IV = indica validez

Detection:
  - Desencriptación falla = log de intento malicioso
  - Posible breach = investigar inmediatamente
```

---

## Auditoría y Logging

### Eventos Auditados

```
TIER 1 - CRÍTICO:
  - Crear credencial nueva
  - Acceder a credencial sensible (Jira, GitHub token)
  - Modificar permisos de credencial
  - Rotar secreto
  - Eliminar credencial
  - Intento fallido de acceso
  - Desencriptación fallida

TIER 2 - IMPORTANTE:
  - Listar credenciales (quién y cuándo)
  - Ver metadata (quién)
  - Exportar credenciales
  - Cambiar expiración

TIER 3 - INFORMATIVO:
  - Healthcheck
  - Errores transitorios
  - Accesos exitosos (normal)
```

### Retención de Logs

```
RETENTION POLICY

Recent (0-30 días)
  - Online, fast access
  - PostgreSQL (access_logs table)

Warm (30-90 días)
  - PostgreSQL, daily archive
  - Queries lentas permitidas

Cold (90-365 días)
  - S3 (MinIO) compressed archive
  - No queries online

Deletion (>365 días)
  - Purgar si no hay hold
  - Cumplimiento con GDPR/CCPA
```

### Consulta de Logs

```python
# Ejemplo: Auditar acceso a credencial específica

GET /v1/audit/credentials/{credential_id}?
    limit=100&
    offset=0&
    start_date=2026-01-01T00:00:00Z&
    end_date=2026-01-07T23:59:59Z

Response:
{
  "total": 245,
  "limit": 100,
  "offset": 0,
  "logs": [
    {
      "id": "log-123",
      "credential_id": "cred-abc",
      "accessed_by": "user-456",
      "access_type": "READ",
      "accessed_at": "2026-01-07T15:30:00Z",
      "ip_address": "192.168.1.100",
      "user_agent": "Mozilla/5.0...",
      "status": "SUCCESS"
    }
  ]
}
```

---

## Cumplimiento Normativo

### GDPR

```
Artículo 32 - Seguridad del Procesamiento:

- Pseudonimización: user_id (no nombre completo)
- Encriptación: AES-256-GCM
- Confidencialidad: Solo acceso autorizado
- Integridad: Auditoría + AEAD tags
- Disponibilidad: Backups, redundancia
- Resilencia: Recovery procedures
- Testing: Security audits regularmente

Derecho al Olvido:
  - DELETE /v1/credentials/{id}
  - Soft delete (marcar como deleted)
  - Purgar de backups después de 30 días
  - Certificado de destrucción generado
```

### SOC 2 Type II

```
CC6 - Logical Access Controls
  - Autenticación multi-nivel
  - Authorization por roles
  - Auditoría de accesos
  - MFA para admin

CC7 - System Monitoring
  - Logging de eventos
  - Alertas de anomalías
  - Integridad de logs
  - Retención de logs

CC9 - Encryption & Key Management
  - Encriptación en reposo
  - Encriptación en tránsito
  - Key management policies
  - Key rotation procedures
```

---

## Matriz de Amenazas

### Amenazas vs Mitigaciones

```
AMENAZA                    RIESGO    MITIGACIÓN
──────────────────────────────────────────────────────────
Credenciales en logs       CRÍTICO   - No loguear valores
                                    - PII redaction
                                    - Log encryption

Credenciales en DB sin     CRÍTICO   - AES-256-GCM
encriptación

Acceso no autorizado       CRÍTICO   - JWT + RBAC
                                    - Auditoría
                                    - IP whitelisting

Key compromise             CRÍTICO   - Key rotation (90d)
                                    - AWS KMS/Vault
                                    - Segregation of duties

DB breach                  ALTO      - Encrypted values
                                    - No plaintext ever
                                    - Key in env var

Man-in-the-middle          ALTO      - TLS 1.3
                                    - Certificate pinning
                                    - mTLS inter-service

Weak encryption algo       ALTO      - AES-256-GCM
                                    - No MD5/SHA1
                                    - Regular updates

Timing attacks             MEDIO     - Constant-time compare
                                    - No early exit
                                    - Blinding techniques

Token reuse                MEDIO     - Short expiration
                                    - Token rotation
                                    - Revocation list

Privilege escalation       MEDIO     - Input validation
                                    - RBAC enforcement
                                    - Audit logging
```

---

## Testing y Validación

### Security Testing

```bash
# Unit tests
pytest tests/test_encryption.py
pytest tests/test_vault_service.py

# Integration tests
pytest tests/test_vault_endpoints.py

# OWASP Top 10
pytest tests/test_security/

# Penetration testing (manual)
./scripts/pentest_vault.sh

# Dependency scanning
pip-audit
safety check
```

### Vulnerability Scanning

```bash
# Container image scanning
trivy image ai-factory-credentials-vault:latest

# Dependency vulnerabilities
pip-audit requirements.txt

# Code scanning
bandit -r services/data/credentials-vault-service/
```

---

## Checklist de Implementación

- Encriptación AES-256-GCM
- Auditoría completa
- RBAC implementado
- Database encryption
- TLS for APIs
- Secret rotation capability
- [ ] MFA para admin access
- [ ] IP whitelisting
- [ ] Hardware security module (HSM)
- [ ] Automated key rotation

---

## Incident Response

### En caso de compromiso de credenciales:

1. INMEDIATO (5 min)
   ```bash
   # Revocar credencial
   DELETE /v1/credentials/{id}
   
   # Alertar a usuarios afectados
   POST /v1/incidents/notify
   ```

2. CORTO PLAZO (30 min)
   - Investigar logs de auditoría
   - Identificar qué datos se accedieron
   - Reporte de incident

3. MEDIO PLAZO (24 h)
   - Root cause analysis
   - Implementar controles adicionales
   - Comunicación a afectados

4. LARGO PLAZO
   - Post-mortem
   - Update procedures
   - Security training

---

## Referencias y Recursos

- OWASP Top 10: https://owasp.org/www-project-top-ten/
- NIST Cybersecurity Framework: https://www.nist.gov/cyberframework
- CWE/SANS Top 25: https://cwe.mitre.org/top25/
- PCI DSS v4.0: https://www.pcisecuritystandards.org/

---

**Documento elaborado:** Enero 2026  
**Próxima revisión:** Abril 2026  
**Mantener actualizado:** Semestralmente
