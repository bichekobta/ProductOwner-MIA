# 🔐 Secrets Directory

Este directorio contiene **credenciales sensibles** que NO deben subirse a Git.

---

## 📋 ¿Qué son Secrets?

**Secrets** son credenciales privadas como:
- 🔑 API Tokens (GitHub, OpenAI, etc.)
- 🔐 Passwords (Base de datos, etc.)
- 🎫 Access Keys (MinIO, AWS, etc.)

**¿Por qué externalizarlos?**
- ✅ Seguridad: No exponer credenciales en Git
- ✅ Rotación: Cambiar secrets sin modificar código
- ✅ Auditoría: Saber quién accede a qué

---

## 📂 Estructura de Archivos

```
secrets/
├── README.md           # Este archivo
├── .gitignore          # Previene commit accidental
├── *.example           # Templates (SÍ se suben a Git)
└── *.txt               # Secrets reales (NO se suben a Git)
```

---

## 🔧 Secrets Requeridos

### Críticos (Obligatorios)

| Archivo | Descripción | Ejemplo |
|---------|-------------|---------|
| `github_token.txt` | GitHub Personal Access Token | `ghp_abc123...` |
| `atlassian_api_token.txt` | Atlassian API Token (Jira/Confluence) | `ATATT3x...` |
| `postgres_password.txt` | PostgreSQL Password | `my-secure-pass` |
| `openai_api_key.txt` | OpenAI API Key | `sk-proj-...` |

### Importantes (Opcionales pero recomendados)

| Archivo | Descripción | Ejemplo |
|---------|-------------|---------|
| `minio_access_key.txt` | MinIO Access Key | `minioadmin` |
| `minio_secret_key.txt` | MinIO Secret Key | `minioadmin123` |
| `groq_api_key.txt` | Groq API Key | `gsk_...` |
| `gemini_api_key.txt` | Google Gemini API Key | `AIza...` |

### Opcionales

| Archivo | Descripción | Ejemplo |
|---------|-------------|---------|
| `qdrant_api_key.txt` | Qdrant API Key (si usas Qdrant Cloud) | `xyz...` |
| `grafana_admin_password.txt` | Grafana Admin Password | `admin` |

---

## 🚀 Setup Inicial

### Paso 1: Copiar Templates

```bash
cd /home/apiux-dev-ia/apps/ai-factory/secrets

# Copiar templates de ejemplo
cp github_token.example github_token.txt
cp atlassian_api_token.example atlassian_api_token.txt
cp postgres_password.example postgres_password.txt
cp openai_api_key.example openai_api_key.txt
```

### Paso 2: Editar con tus credenciales reales

```bash
# Editar cada archivo con tu editor favorito
nano github_token.txt
nano atlassian_api_token.txt
nano postgres_password.txt
nano openai_api_key.txt
```

**⚠️ IMPORTANTE**: 
- Cada archivo debe contener SOLO el secret, sin saltos de línea extras
- Ejemplo: `echo -n "ghp_abc123xyz" > github_token.txt`

### Paso 3: Verificar permisos

```bash
# Los secrets deben ser readable solo por el owner
chmod 600 *.txt

# Verificar
ls -la *.txt
# Esperado: -rw------- (solo owner puede leer/escribir)
```

---

## 🔍 Verificación

### Comprobar que secrets existen

```bash
ls -1 secrets/*.txt
```

Deberías ver:
```
secrets/github_token.txt
secrets/atlassian_api_token.txt
secrets/postgres_password.txt
secrets/openai_api_key.txt
...
```

### Comprobar que NO están en Git

```bash
git status secrets/
```

Deberías ver:
```
nothing to commit (secrets are ignored)
```

---

## 🔐 Uso en Docker Compose

Los secrets se montan automáticamente en `/run/secrets/` dentro de los contenedores:

```yaml
# docker-compose.yml
services:
  mcp-hub:
    secrets:
      - github_token
      - atlassian_api_token

secrets:
  github_token:
    file: ./secrets/github_token.txt
  atlassian_api_token:
    file: ./secrets/atlassian_api_token.txt
```

### Leer secrets en código Python

```python
# Función helper para leer secrets
def read_secret(secret_name):
    """Lee un secret de Docker Secrets"""
    secret_path = f"/run/secrets/{secret_name}"
    try:
        with open(secret_path, 'r') as f:
            return f.read().strip()
    except FileNotFoundError:
        # Fallback a variable de ambiente
        return os.getenv(secret_name.upper())

# Uso
github_token = read_secret('github_token')
```

---

## 🛡️ Mejores Prácticas

### ✅ Hacer

- ✅ Usar secrets para TODAS las credenciales
- ✅ Rotar secrets regularmente (cada 90 días)
- ✅ Usar secretos diferentes por ambiente (dev/staging/prod)
- ✅ Documentar qué service usa qué secret
- ✅ Limitar permisos (chmod 600)

### ❌ NO Hacer

- ❌ Nunca commitear `*.txt` a Git
- ❌ Nunca enviar secrets por Slack/Email
- ❌ Nunca hardcodear secrets en código
- ❌ Nunca compartir secrets entre proyectos
- ❌ Nunca loggear secrets en consola

---

## 🔄 Rotación de Secrets

### Proceso recomendado (cada 90 días)

1. Generar nuevo secret en el servicio externo (GitHub, OpenAI, etc.)
2. Actualizar archivo local: `echo -n "NEW_TOKEN" > github_token.txt`
3. Reiniciar servicio: `docker compose restart mcp-hub`
4. Verificar que funciona: `docker logs mcp-hub --tail 50`
5. Revocar secret antiguo en servicio externo

---

## 🚨 ¿Qué hacer si commiteas un secret accidentalmente?

### 1. Remover del historial de Git

```bash
# Remover archivo del historial
git filter-branch --force --index-filter \
  "git rm --cached --ignore-unmatch secrets/github_token.txt" \
  --prune-empty --tag-name-filter cat -- --all

# Force push (PELIGROSO - coordinar con equipo)
git push --force --all
```

### 2. Revocar el secret comprometido

- GitHub: Settings → Developer settings → Personal access tokens → Revoke
- OpenAI: API Keys → Revoke key
- Atlassian: Account Settings → Security → API tokens → Delete

### 3. Generar nuevo secret

- Generar nuevo token/password
- Actualizar archivo local
- Reiniciar servicios

---

## 📚 Referencias

- [Docker Secrets Documentation](https://docs.docker.com/engine/swarm/secrets/)
- [GitHub Token Best Practices](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
- [OWASP Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)

---

**Última actualización**: 27 de Octubre 2025  
**Versión**: 1.0.0

