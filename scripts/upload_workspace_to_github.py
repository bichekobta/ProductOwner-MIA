#!/usr/bin/env python3
"""
Script para subir manualmente archivos del workspace a GitHub usando MCP.

Uso:
    python upload_workspace_to_github.py --workspace /ruta/al/workspace --owner tu-usuario --repo mi-repo --branch main
    
O con variables de entorno:
    export GITHUB_OWNER=tu-usuario
    export GITHUB_REPO=mi-repo
    export GITHUB_BRANCH=main
    export PROJECT_ID=tu-project-id  # Opcional, para vault
    export USER_ID=tu-user-id         # Opcional, para vault
    python upload_workspace_to_github.py --workspace /ruta/al/workspace
"""

import argparse
import asyncio
import logging
import os
import sys
from pathlib import Path
from typing import Dict, List, Optional

# Agregar el path del proyecto al sys.path para importar github_client
# Intentar múltiples ubicaciones posibles
script_dir = Path(__file__).parent
possible_paths = [
    Path("/shared/github-client"),  # Dentro del contenedor Docker
    script_dir.parent / "services" / "shared" / "github-client",  # Desde scripts/
    Path(__file__).parent.parent.parent / "services" / "shared" / "github-client",  # Desde raíz
]

for github_client_path in possible_paths:
    if github_client_path.exists():
        sys.path.insert(0, str(github_client_path))
        break

try:
    from github_client import (
        push_code_to_github,
        ensure_github_repository,
        GitHubIntegrationError,
    )
except ImportError as e:
    print("❌ Error: No se pueden importar las dependencias de github_client")
    print(f"   Error: {e}")
    print("\n💡 Solución:")
    print("   1. Asegúrate de estar en el entorno virtual correcto")
    print("   2. O ejecuta el script desde dentro del contenedor Docker")
    print("   3. O instala las dependencias: pip install httpx")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def collect_workspace_files(workspace_path: Path, exclude_dirs: List[str] = None) -> List[Dict[str, str]]:
    """
    Recopila todos los archivos del workspace y los prepara para subir.
    
    Args:
        workspace_path: Ruta del workspace
        exclude_dirs: Lista de directorios a excluir (ej: ['.artifacts', '.git'])
    
    Returns:
        Lista de diccionarios con 'path' y 'content'
    """
    if exclude_dirs is None:
        exclude_dirs = ['.artifacts', '.git', '__pycache__', '.pytest_cache', 'node_modules']
    
    files_to_upload = []
    workspace_path = Path(workspace_path).resolve()
    
    logger.info(f"📁 Escaneando workspace: {workspace_path}")
    
    for root, dirs, files in os.walk(workspace_path):
        # Filtrar directorios excluidos
        dirs[:] = [d for d in dirs if d not in exclude_dirs]
        
        for file in files:
            file_path = Path(root) / file
            
            # Saltar archivos ocultos y temporales
            if file.startswith('.') and file not in ['.gitignore', '.env.example']:
                continue
            
            # Calcular path relativo al workspace
            try:
                relative_path = file_path.relative_to(workspace_path)
                relative_path_str = str(relative_path).replace('\\', '/')  # Normalizar a /
                
                # Leer contenido del archivo
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    
                    files_to_upload.append({
                        "path": relative_path_str,
                        "content": content
                    })
                    logger.debug(f"✅ Agregado: {relative_path_str}")
                    
                except UnicodeDecodeError:
                    logger.warning(f"⚠️ No se pudo leer {relative_path_str} (archivo binario o encoding no UTF-8)")
                    continue
                except Exception as e:
                    logger.warning(f"⚠️ Error leyendo {relative_path_str}: {e}")
                    continue
                    
            except ValueError:
                # Archivo fuera del workspace (no debería pasar)
                continue
    
    logger.info(f"📦 Total de archivos a subir: {len(files_to_upload)}")
    return files_to_upload


async def upload_workspace_to_github(
    workspace_path: str,
    owner: str,
    repo: str,
    branch_name: str = "main",
    base_branch: str = "main",
    commit_message: Optional[str] = None,
    mcp_hub_url: Optional[str] = None,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
    ensure_repo: bool = True,
    private: bool = True,
) -> Dict:
    """
    Sube todos los archivos del workspace a GitHub usando MCP.
    
    Args:
        workspace_path: Ruta del workspace
        owner: Usuario u organización de GitHub
        repo: Nombre del repositorio
        branch_name: Nombre de la rama donde subir (default: "main")
        base_branch: Rama base para crear nueva rama (default: "main")
        commit_message: Mensaje de commit (default: auto-generado)
        mcp_hub_url: URL del MCP Hub (default: desde env o http://mcp-hub:8001)
        project_id: ID del proyecto para vault (opcional)
        user_id: ID del usuario para vault (opcional)
        ensure_repo: Crear repositorio si no existe (default: True)
        private: Crear repositorio como privado (default: True)
    
    Returns:
        Dict con resultado de la operación
    """
    workspace_path = Path(workspace_path).resolve()
    
    if not workspace_path.exists():
        raise ValueError(f"Workspace no existe: {workspace_path}")
    
    # Configurar MCP Hub URL
    if mcp_hub_url is None:
        mcp_hub_url = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
    
    logger.info("=" * 80)
    logger.info("🚀 Iniciando subida manual a GitHub")
    logger.info("=" * 80)
    logger.info(f"📁 Workspace: {workspace_path}")
    logger.info(f"👤 Owner: {owner}")
    logger.info(f"📦 Repo: {repo}")
    logger.info(f"🌿 Branch: {branch_name}")
    logger.info(f"🔗 MCP Hub: {mcp_hub_url}")
    if project_id:
        logger.info(f"🆔 Project ID: {project_id}")
    if user_id:
        logger.info(f"👤 User ID: {user_id}")
    logger.info("=" * 80)
    
    # Paso 1: Recopilar archivos
    logger.info("\n📋 Paso 1: Recopilando archivos del workspace...")
    files_to_commit = collect_workspace_files(workspace_path)
    
    if not files_to_commit:
        raise ValueError("No se encontraron archivos para subir en el workspace")
    
    logger.info(f"✅ {len(files_to_commit)} archivos listos para subir")
    for file_info in files_to_commit[:10]:  # Mostrar primeros 10
        logger.info(f"   - {file_info['path']}")
    if len(files_to_commit) > 10:
        logger.info(f"   ... y {len(files_to_commit) - 10} más")
    
    # Paso 2: Asegurar que el repositorio existe
    if ensure_repo:
        logger.info(f"\n📋 Paso 2: Verificando repositorio {owner}/{repo}...")
        try:
            repo_result = await ensure_github_repository(
                mcp_hub_url=mcp_hub_url,
                owner=owner,
                repo=repo,
                description=f"Proyecto subido manualmente desde workspace {workspace_path.name}",
                private=private,
                auto_init=True,
                project_id=project_id,
                user_id=user_id,
                session_id="manual-upload",
            )
            if repo_result.get("created"):
                logger.info(f"✅ Repositorio creado: https://github.com/{owner}/{repo}")
            else:
                logger.info(f"ℹ️ Repositorio ya existe: https://github.com/{owner}/{repo}")
        except Exception as e:
            logger.warning(f"⚠️ Error verificando repositorio (continuando): {e}")
    
    # Paso 3: Generar mensaje de commit
    if commit_message is None:
        commit_message = f"feat: subida manual de archivos del workspace\n\n"
        commit_message += f"- {len(files_to_commit)} archivos subidos\n"
        commit_message += f"- Workspace: {workspace_path.name}\n"
        commit_message += f"- Branch: {branch_name}"
    
    # Paso 4: Subir archivos
    logger.info(f"\n📋 Paso 3: Subiendo {len(files_to_commit)} archivos a GitHub...")
    logger.info(f"   Branch: {branch_name}")
    logger.info(f"   Commit: {commit_message[:50]}...")
    
    try:
        result = await push_code_to_github(
            mcp_hub_url=mcp_hub_url,
            owner=owner,
            repo=repo,
            branch_name=branch_name,
            commit_message=commit_message,
            files_to_commit=files_to_commit,
            base_branch=base_branch,
            session_id="manual-upload",
            project_id=project_id,
            user_id=user_id,
        )
        
        if result.get("success"):
            logger.info("\n" + "=" * 80)
            logger.info("✅ ¡Subida exitosa!")
            logger.info("=" * 80)
            logger.info(f"📦 Repositorio: {result.get('repository_url')}")
            logger.info(f"🌿 Branch: {result.get('branch')}")
            logger.info(f"🔗 Branch URL: {result.get('branch_url', 'N/A')}")
            logger.info(f"📝 Commit SHA: {result.get('commit_sha', 'N/A')}")
            logger.info(f"📄 Archivos: {result.get('files_count', 0)}")
            logger.info("=" * 80)
        else:
            logger.error("\n❌ La subida falló:")
            for error in result.get("errors", []):
                logger.error(f"   - {error}")
        
        return result
        
    except GitHubIntegrationError as e:
        logger.error(f"\n❌ Error de integración con GitHub: {e}")
        raise
    except Exception as e:
        logger.error(f"\n❌ Error inesperado: {e}", exc_info=True)
        raise


def main():
    """Función principal del script."""
    parser = argparse.ArgumentParser(
        description="Sube archivos del workspace a GitHub usando MCP",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  # Básico
  python upload_workspace_to_github.py --workspace /ruta/al/workspace --owner mi-usuario --repo mi-proyecto
  
  # Con branch personalizado
  python upload_workspace_to_github.py --workspace /ruta/al/workspace --owner mi-usuario --repo mi-proyecto --branch feature/nueva-funcionalidad
  
  # Con mensaje de commit personalizado
  python upload_workspace_to_github.py --workspace /ruta/al/workspace --owner mi-usuario --repo mi-proyecto --message "feat: nueva implementación"
  
  # Con vault (project_id y user_id)
  python upload_workspace_to_github.py --workspace /ruta/al/workspace --owner mi-usuario --repo mi-proyecto --project-id proj-123 --user-id user-456
  
  # Para el workspace específico
  python upload_workspace_to_github.py --workspace /home/apiux-dev-ia/apps/ai-factory-dev/workspace/9deeae9d-363a-4b3f-864d-8f8ed745e62b --owner tu-usuario --repo mi-repo
        """
    )
    
    # Argumentos requeridos
    parser.add_argument(
        "--workspace",
        type=str,
        required=True,
        help="Ruta del workspace a subir",
    )
    parser.add_argument(
        "--owner",
        type=str,
        default=os.getenv("GITHUB_OWNER"),
        help="Usuario u organización de GitHub (o variable GITHUB_OWNER)",
    )
    parser.add_argument(
        "--repo",
        type=str,
        default=os.getenv("GITHUB_REPO"),
        help="Nombre del repositorio (o variable GITHUB_REPO)",
    )
    
    # Argumentos opcionales
    parser.add_argument(
        "--branch",
        type=str,
        default=os.getenv("GITHUB_BRANCH", "main"),
        help="Rama donde subir (default: main o GITHUB_BRANCH)",
    )
    parser.add_argument(
        "--base-branch",
        type=str,
        default="main",
        help="Rama base para crear nueva rama (default: main)",
    )
    parser.add_argument(
        "--message",
        type=str,
        default=None,
        help="Mensaje de commit personalizado",
    )
    parser.add_argument(
        "--mcp-hub-url",
        type=str,
        default=os.getenv("MCP_HUB_URL", "http://mcp-hub:8001"),
        help="URL del MCP Hub (default: http://mcp-hub:8001 o MCP_HUB_URL)",
    )
    parser.add_argument(
        "--project-id",
        type=str,
        default=os.getenv("PROJECT_ID"),
        help="ID del proyecto para vault (opcional, o variable PROJECT_ID)",
    )
    parser.add_argument(
        "--user-id",
        type=str,
        default=os.getenv("USER_ID"),
        help="ID del usuario para vault (opcional, o variable USER_ID)",
    )
    parser.add_argument(
        "--no-ensure-repo",
        action="store_true",
        help="No crear repositorio si no existe",
    )
    parser.add_argument(
        "--public",
        action="store_true",
        help="Crear repositorio como público (default: privado)",
    )
    
    args = parser.parse_args()
    
    # Validar argumentos requeridos
    if not args.owner:
        logger.error("❌ --owner es requerido (o variable GITHUB_OWNER)")
        sys.exit(1)
    
    if not args.repo:
        logger.error("❌ --repo es requerido (o variable GITHUB_REPO)")
        sys.exit(1)
    
    # Ejecutar subida
    try:
        result = asyncio.run(
            upload_workspace_to_github(
                workspace_path=args.workspace,
                owner=args.owner,
                repo=args.repo,
                branch_name=args.branch,
                base_branch=args.base_branch,
                commit_message=args.message,
                mcp_hub_url=args.mcp_hub_url,
                project_id=args.project_id,
                user_id=args.user_id,
                ensure_repo=not args.no_ensure_repo,
                private=not args.public,
            )
        )
        
        if result.get("success"):
            sys.exit(0)
        else:
            sys.exit(1)
            
    except KeyboardInterrupt:
        logger.info("\n⚠️ Operación cancelada por el usuario")
        sys.exit(130)
    except Exception as e:
        logger.error(f"\n❌ Error fatal: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

