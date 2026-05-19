#!/usr/bin/env python3
"""
GitHub MCP - Ejemplo: Crear Proyecto desde Cero

Este script demuestra cómo usar el GitHub MCP para:
1. Crear un repositorio
2. Subir archivos iniciales
3. Crear branches
4. Crear issues
5. Crear y mergear PRs

Autor: IA-Factory Team
Fecha: 2025-10-10
"""

import requests
import json
import time
from typing import Dict, Any, List

# Configuración
MCP_HUB_URL = "http://localhost:8001"
GITHUB_USER = "tu-usuario"  # Cambiar por tu usuario de GitHub
REPO_NAME = "demo-nodejs-api"


class GitHubMCPClient:
    """Cliente para interactuar con GitHub MCP"""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
    
    def call_tool(self, tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Llamar a una herramienta del MCP"""
        url = f"{self.base_url}/mcp/tools/call"
        payload = {
            "name": tool_name,
            "arguments": arguments
        }
        
        print(f"\n🔧 Llamando herramienta: {tool_name}")
        print(f"   Argumentos: {json.dumps(arguments, indent=2)}")
        
        response = self.session.post(url, json=payload)
        response.raise_for_status()
        
        result = response.json()
        print(f"✅ Resultado: {json.dumps(result, indent=2)[:200]}...")
        
        return result
    
    def health_check(self) -> Dict[str, Any]:
        """Verificar estado del MCP Hub"""
        url = f"{self.base_url}/health"
        response = self.session.get(url)
        response.raise_for_status()
        return response.json()


def main():
    """Función principal"""
    
    print("=" * 80)
    print("🚀 GitHub MCP - Crear Proyecto desde Cero")
    print("=" * 80)
    
    # Inicializar cliente
    client = GitHubMCPClient(MCP_HUB_URL)
    
    # Verificar conectividad
    print("\n📡 Verificando conectividad con MCP Hub...")
    health = client.health_check()
    print(f"✅ MCP Hub Status: {health['status']}")
    print(f"   Plugins: {health['plugins']['loaded']}")
    print(f"   Total Tools: {health['tools']['count']}")
    
    # ========================================================================
    # PASO 1: Crear Repositorio
    # ========================================================================
    print("\n" + "=" * 80)
    print("📦 PASO 1: Crear Repositorio")
    print("=" * 80)
    
    repo_result = client.call_tool("create_repository", {
        "name": REPO_NAME,
        "description": "Demo: API REST con Node.js, Express y PostgreSQL",
        "private": False,
        "auto_init": True,
        "gitignore_template": "Node",
        "license_template": "mit"
    })
    
    print(f"✅ Repositorio creado: https://github.com/{GITHUB_USER}/{REPO_NAME}")
    
    # Esperar un poco para que GitHub procese
    time.sleep(2)
    
    # ========================================================================
    # PASO 2: Subir Archivos Iniciales
    # ========================================================================
    print("\n" + "=" * 80)
    print("📄 PASO 2: Subir Archivos Iniciales")
    print("=" * 80)
    
    # Contenido de package.json
    package_json = {
        "name": REPO_NAME,
        "version": "1.0.0",
        "description": "API REST con Express y PostgreSQL",
        "main": "src/index.js",
        "scripts": {
            "start": "node src/index.js",
            "dev": "nodemon src/index.js",
            "test": "jest"
        },
        "dependencies": {
            "express": "^4.18.2",
            "pg": "^8.11.3",
            "dotenv": "^16.3.1",
            "cors": "^2.8.5"
        },
        "devDependencies": {
            "nodemon": "^3.0.1",
            "jest": "^29.7.0",
            "supertest": "^6.3.3"
        }
    }
    
    # Contenido del servidor Express
    server_code = """const express = require('express');
const cors = require('cors');
require('dotenv').config();

const app = express();
const PORT = process.env.PORT || 3000;

// Middlewares
app.use(cors());
app.use(express.json());

// Rutas
app.get('/', (req, res) => {
  res.json({ 
    message: 'API funcionando correctamente',
    version: '1.0.0',
    status: 'healthy'
  });
});

app.get('/api/users', (req, res) => {
  res.json([
    { id: 1, name: 'Usuario Demo 1', email: 'user1@example.com' },
    { id: 2, name: 'Usuario Demo 2', email: 'user2@example.com' }
  ]);
});

// Error handler
app.use((err, req, res, next) => {
  console.error(err.stack);
  res.status(500).json({ error: 'Algo salió mal!' });
});

// Iniciar servidor
app.listen(PORT, () => {
  console.log(`🚀 Servidor corriendo en puerto ${PORT}`);
});

module.exports = app;
"""
    
    # Archivo .env.example
    env_example = """# Puerto del servidor
PORT=3000

# Base de datos PostgreSQL
DATABASE_URL=postgresql://user:password@localhost:5432/mydb
DB_HOST=localhost
DB_PORT=5432
DB_NAME=mydb
DB_USER=user
DB_PASSWORD=password

# Entorno
NODE_ENV=development

# JWT Secret (cambiar en producción)
JWT_SECRET=your-secret-key-here

# CORS
CORS_ORIGIN=http://localhost:3000
"""
    
    # Dockerfile
    dockerfile = """FROM node:18-alpine

WORKDIR /app

COPY package*.json ./
RUN npm install --production

COPY . .

EXPOSE 3000

CMD ["npm", "start"]
"""
    
    # docker-compose.yml
    docker_compose = """version: '3.8'

services:
  api:
    build: .
    ports:
      - "3000:3000"
    environment:
      - PORT=3000
      - DATABASE_URL=postgresql://postgres:postgres@db:5432/mydb
    depends_on:
      - db
    restart: unless-stopped

  db:
    image: postgres:15-alpine
    environment:
      - POSTGRES_DB=mydb
      - POSTGRES_USER=postgres
      - POSTGRES_PASSWORD=postgres
    ports:
      - "5432:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    restart: unless-stopped

volumes:
  postgres_data:
"""
    
    # Test básico
    test_code = """const request = require('supertest');
const app = require('../src/index');

describe('API Tests', () => {
  test('GET / should return API status', async () => {
    const res = await request(app).get('/');
    expect(res.statusCode).toBe(200);
    expect(res.body.message).toBe('API funcionando correctamente');
  });

  test('GET /api/users should return users array', async () => {
    const res = await request(app).get('/api/users');
    expect(res.statusCode).toBe(200);
    expect(Array.isArray(res.body)).toBe(true);
    expect(res.body.length).toBeGreaterThan(0);
  });
});
"""
    
    # Subir todos los archivos en batch
    files_result = client.call_tool("push_files", {
        "owner": GITHUB_USER,
        "repo": REPO_NAME,
        "branch": "main",
        "files": [
            {
                "path": "package.json",
                "content": json.dumps(package_json, indent=2)
            },
            {
                "path": "src/index.js",
                "content": server_code
            },
            {
                "path": ".env.example",
                "content": env_example
            },
            {
                "path": "Dockerfile",
                "content": dockerfile
            },
            {
                "path": "docker-compose.yml",
                "content": docker_compose
            },
            {
                "path": "tests/server.test.js",
                "content": test_code
            }
        ],
        "message": """feat: estructura inicial del proyecto

- Configuración de package.json con dependencias
- Servidor Express con endpoints básicos
- Configuración Docker y docker-compose
- Tests con Jest
- Variables de entorno ejemplo
"""
    })
    
    print("✅ Archivos subidos exitosamente")
    
    time.sleep(2)
    
    # ========================================================================
    # PASO 3: Actualizar README
    # ========================================================================
    print("\n" + "=" * 80)
    print("📝 PASO 3: Actualizar README")
    print("=" * 80)
    
    readme_content = f"""# {REPO_NAME}

API REST construida con Node.js, Express y PostgreSQL.

## 🚀 Inicio Rápido

### Usando Docker (Recomendado)

```bash
# Clonar repositorio
git clone https://github.com/{GITHUB_USER}/{REPO_NAME}.git
cd {REPO_NAME}

# Iniciar con Docker Compose
docker-compose up -d

# Ver logs
docker-compose logs -f api
```

La API estará disponible en `http://localhost:3000`

### Instalación Manual

```bash
# Instalar dependencias
npm install

# Configurar variables de entorno
cp .env.example .env
# Editar .env con tus configuraciones

# Iniciar en modo desarrollo
npm run dev

# Iniciar en producción
npm start
```

## 📁 Estructura del Proyecto

```
{REPO_NAME}/
├── src/
│   └── index.js          # Punto de entrada de la aplicación
├── tests/
│   └── server.test.js    # Tests con Jest
├── package.json          # Dependencias y scripts
├── Dockerfile            # Imagen Docker
├── docker-compose.yml    # Orquestación de servicios
├── .env.example          # Variables de entorno ejemplo
└── README.md             # Este archivo
```

## 🛠️ Tecnologías

- **Node.js** - Runtime de JavaScript
- **Express** - Framework web
- **PostgreSQL** - Base de datos relacional
- **Docker** - Containerización
- **Jest** - Testing framework

## 📝 API Endpoints

### GET /
Retorna el estado de la API.

**Response:**
```json
{{
  "message": "API funcionando correctamente",
  "version": "1.0.0",
  "status": "healthy"
}}
```

### GET /api/users
Retorna lista de usuarios (demo).

**Response:**
```json
[
  {{"id": 1, "name": "Usuario Demo 1", "email": "user1@example.com"}},
  {{"id": 2, "name": "Usuario Demo 2", "email": "user2@example.com"}}
]
```

## 🧪 Testing

```bash
# Ejecutar todos los tests
npm test

# Ejecutar tests en modo watch
npm test -- --watch

# Ejecutar tests con coverage
npm test -- --coverage
```

## 🐳 Docker

### Build de la imagen

```bash
docker build -t {REPO_NAME} .
```

### Ejecutar contenedor

```bash
docker run -p 3000:3000 --env-file .env {REPO_NAME}
```

## 🔐 Variables de Entorno

Ver `.env.example` para la lista completa de variables requeridas.

Variables principales:
- `PORT` - Puerto del servidor (default: 3000)
- `DATABASE_URL` - URL de conexión a PostgreSQL
- `JWT_SECRET` - Secret para tokens JWT
- `NODE_ENV` - Entorno (development/production)

## 📦 Dependencias Principales

- `express` - Framework web
- `pg` - Cliente de PostgreSQL
- `dotenv` - Gestión de variables de entorno
- `cors` - Habilitación de CORS

## 🤝 Contribuir

1. Fork el proyecto
2. Crea tu feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit tus cambios (`git commit -m 'Add some AmazingFeature'`)
4. Push a la branch (`git push origin feature/AmazingFeature`)
5. Abre un Pull Request

## 📄 Licencia

Este proyecto está bajo la Licencia MIT. Ver el archivo `LICENSE` para más detalles.

## 👤 Autor

Creado con ❤️ usando [IA-Factory](https://github.com/{GITHUB_USER}/ai-factory)

---

**¿Preguntas o sugerencias?** Abre un [issue](https://github.com/{GITHUB_USER}/{REPO_NAME}/issues)
"""
    
    # Primero necesitamos obtener el SHA del README.md actual
    try:
        readme_info = client.call_tool("get_file_contents", {
            "owner": GITHUB_USER,
            "repo": REPO_NAME,
            "path": "README.md",
            "branch": "main"
        })
        
        # Extraer SHA del contenido retornado
        # Nota: Esto depende del formato de respuesta del MCP
        readme_sha = None  # Placeholder - ajustar según formato real
        
    except Exception as e:
        print(f"⚠️ No se pudo obtener SHA del README: {e}")
        readme_sha = None
    
    # Actualizar README
    readme_args = {
        "owner": GITHUB_USER,
        "repo": REPO_NAME,
        "path": "README.md",
        "content": readme_content,
        "message": "docs: actualizar README con documentación completa",
        "branch": "main"
    }
    
    if readme_sha:
        readme_args["sha"] = readme_sha
    
    readme_result = client.call_tool("create_or_update_file", readme_args)
    
    print("✅ README actualizado")
    
    time.sleep(2)
    
    # ========================================================================
    # PASO 4: Crear Branch de Desarrollo
    # ========================================================================
    print("\n" + "=" * 80)
    print("🌿 PASO 4: Crear Branch de Desarrollo")
    print("=" * 80)
    
    branch_result = client.call_tool("create_branch", {
        "owner": GITHUB_USER,
        "repo": REPO_NAME,
        "branch": "develop",
        "from_branch": "main"
    })
    
    print("✅ Branch 'develop' creada")
    
    time.sleep(1)
    
    # ========================================================================
    # PASO 5: Crear Issues para el Backlog
    # ========================================================================
    print("\n" + "=" * 80)
    print("🐛 PASO 5: Crear Issues")
    print("=" * 80)
    
    issues = [
        {
            "title": "Implementar autenticación JWT",
            "body": """## Descripción
Implementar sistema de autenticación con JSON Web Tokens.

## Tareas
- [ ] Instalar dependencias (jsonwebtoken, bcrypt)
- [ ] Crear modelo de Usuario
- [ ] Implementar endpoint de registro
- [ ] Implementar endpoint de login
- [ ] Crear middleware de autenticación
- [ ] Proteger rutas privadas
- [ ] Agregar tests

## Criterios de Aceptación
- Usuario puede registrarse con email y contraseña
- Usuario puede hacer login y recibe un JWT válido
- Las rutas protegidas validan el token correctamente
- Los tests pasan exitosamente""",
            "labels": ["enhancement", "backend", "security"]
        },
        {
            "title": "Configurar base de datos PostgreSQL con Sequelize",
            "body": """## Descripción
Configurar conexión a PostgreSQL usando Sequelize ORM.

## Tareas
- [ ] Instalar Sequelize y pg
- [ ] Configurar conexión en src/config/database.js
- [ ] Crear modelos (User, Post, Comment)
- [ ] Crear migraciones
- [ ] Crear seeds de datos de prueba
- [ ] Agregar validaciones
- [ ] Documentar esquema de BD

## Criterios de Aceptación
- La aplicación se conecta correctamente a PostgreSQL
- Los modelos están definidos con relaciones
- Las migraciones ejecutan sin errores
- Los seeds populan datos de prueba""",
            "labels": ["enhancement", "backend", "database"]
        },
        {
            "title": "Agregar endpoints CRUD para usuarios",
            "body": """## Descripción
Implementar endpoints RESTful completos para gestión de usuarios.

## Endpoints a Implementar
- `GET /api/users` - Listar usuarios (con paginación)
- `GET /api/users/:id` - Obtener usuario por ID
- `POST /api/users` - Crear usuario
- `PUT /api/users/:id` - Actualizar usuario
- `DELETE /api/users/:id` - Eliminar usuario

## Criterios de Aceptación
- Todos los endpoints funcionan correctamente
- Se incluye paginación en el listado
- Se validan los datos de entrada
- Se manejan errores apropiadamente
- Tests cubren todos los casos""",
            "labels": ["enhancement", "backend", "api"]
        },
        {
            "title": "Implementar logging y monitoreo",
            "body": """## Descripción
Agregar sistema de logging con Winston y métricas básicas.

## Tareas
- [ ] Instalar Winston
- [ ] Configurar niveles de log
- [ ] Agregar logs a endpoints críticos
- [ ] Implementar rotación de logs
- [ ] Agregar middleware de request logging
- [ ] Configurar logs para diferentes entornos

## Criterios de Aceptación
- Los logs se escriben correctamente
- Los logs incluyen timestamp, nivel y contexto
- Los logs se rotan diariamente
- Los errores se loguean con stack trace""",
            "labels": ["enhancement", "infrastructure"]
        },
        {
            "title": "Agregar validación de inputs con Joi",
            "body": """## Descripción
Implementar validación de datos de entrada usando Joi.

## Tareas
- [ ] Instalar Joi
- [ ] Crear schemas de validación
- [ ] Agregar middleware de validación
- [ ] Validar todos los endpoints
- [ ] Mejorar mensajes de error
- [ ] Agregar tests de validación

## Criterios de Aceptación
- Todos los inputs se validan antes de procesarse
- Los mensajes de error son claros y útiles
- Las validaciones incluyen tipos, rangos y formatos
- Los tests cubren casos válidos e inválidos""",
            "labels": ["enhancement", "backend"]
        }
    ]
    
    created_issues = []
    for issue in issues:
        result = client.call_tool("create_issue", {
            "owner": GITHUB_USER,
            "repo": REPO_NAME,
            **issue
        })
        created_issues.append(result)
        print(f"✅ Issue creado: {issue['title']}")
        time.sleep(1)
    
    print(f"\n✅ {len(created_issues)} issues creados")
    
    # ========================================================================
    # PASO 6: Crear Pull Request
    # ========================================================================
    print("\n" + "=" * 80)
    print("🔀 PASO 6: Crear Pull Request")
    print("=" * 80)
    
    # Primero agregamos un cambio en develop
    feature_file = """// Configuración de la aplicación
module.exports = {
  app: {
    name: process.env.APP_NAME || 'demo-nodejs-api',
    version: '1.0.0',
    port: process.env.PORT || 3000
  },
  database: {
    host: process.env.DB_HOST || 'localhost',
    port: process.env.DB_PORT || 5432,
    name: process.env.DB_NAME || 'mydb',
    user: process.env.DB_USER || 'postgres',
    password: process.env.DB_PASSWORD || 'postgres'
  },
  jwt: {
    secret: process.env.JWT_SECRET || 'secret-key',
    expiresIn: '24h'
  }
};
"""
    
    config_result = client.call_tool("create_or_update_file", {
        "owner": GITHUB_USER,
        "repo": REPO_NAME,
        "path": "src/config/app.js",
        "content": feature_file,
        "message": "feat: agregar archivo de configuración centralizado",
        "branch": "develop"
    })
    
    print("✅ Cambio agregado en branch develop")
    
    time.sleep(2)
    
    # Crear PR
    pr_result = client.call_tool("create_pull_request", {
        "owner": GITHUB_USER,
        "repo": REPO_NAME,
        "title": "feat: Configuración centralizada de la aplicación",
        "body": """## Descripción
Este PR agrega un archivo de configuración centralizado para gestionar variables de entorno y configuraciones de la aplicación.

## Cambios
- ✅ Archivo `src/config/app.js` con configuraciones
- ✅ Soporte para variables de entorno
- ✅ Configuraciones para app, database y JWT

## Testing
- [x] La aplicación lee correctamente las configuraciones
- [x] Los valores por defecto funcionan
- [x] Las variables de entorno se aplican correctamente

## Issues Relacionados
Preparación para implementar los issues #1, #2, #3

## Checklist
- [x] El código sigue los estándares del proyecto
- [x] Se agregaron comentarios donde es necesario
- [x] La documentación está actualizada
- [x] Los tests pasan""",
        "head": "develop",
        "base": "main"
    })
    
    print("✅ Pull Request creado")
    print(f"   URL: https://github.com/{GITHUB_USER}/{REPO_NAME}/pulls")
    
    # ========================================================================
    # RESUMEN FINAL
    # ========================================================================
    print("\n" + "=" * 80)
    print("🎉 ¡PROYECTO CREADO EXITOSAMENTE!")
    print("=" * 80)
    
    print(f"""
✅ Repositorio: https://github.com/{GITHUB_USER}/{REPO_NAME}
✅ Archivos subidos: 8 archivos (package.json, src/*, tests/*, Docker, etc.)
✅ Branches creadas: main, develop
✅ Issues creados: {len(created_issues)} issues para el backlog
✅ Pull Request: 1 PR pendiente de review

🚀 Próximos Pasos:
   1. Revisar el repositorio en GitHub
   2. Clonar el repo: git clone https://github.com/{GITHUB_USER}/{REPO_NAME}.git
   3. Revisar y mergear el PR
   4. Empezar a trabajar en los issues del backlog

📚 Documentación:
   - README.md con instrucciones completas
   - .env.example con variables requeridas
   - docker-compose.yml para deployment fácil
""")


if __name__ == "__main__":
    try:
        main()
    except requests.exceptions.ConnectionError:
        print("\n❌ Error: No se pudo conectar al MCP Hub")
        print("   Verifica que los contenedores estén corriendo:")
        print("   docker compose ps")
    except requests.exceptions.HTTPError as e:
        print(f"\n❌ Error HTTP: {e}")
        print("   Revisa los logs: docker logs ia-factory-mcp-hub")
    except Exception as e:
        print(f"\n❌ Error inesperado: {e}")
        import traceback
        traceback.print_exc()

