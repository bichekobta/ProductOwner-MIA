#!/usr/bin/env python3
"""
Script manual para subir un workspace específico a GitHub.
Uso: python manual_github_push.py <project_id> <github_owner> <repo_name>

Ejemplo: python manual_github_push.py b12ede39-bad1-46d0-8437-fb7ccb3ad77b tu-usuario nombre-repo
"""

import os
import sys
import asyncio
from pathlib import Path
from typing import List, Dict
import httpx

# Agregar las rutas necesarias
sys.path.insert(0, '/app/shared')

def collect_workspace_files(workspace_path: str) -> List[Dict[str, str]]:
    """
    Recolecta todos los archivos del workspace excluyendo directorios de sistema.
    
    Returns:
        Lista de diccionarios con 'path' y 'content' de cada archivo
    """
    workspace = Path(workspace_path)
    if not workspace.exists():
        raise ValueError(f"Workspace no encontrado: {workspace_path}")
    
    files = []
    exclude_dirs = {
        '__pycache__', '.git', 'node_modules', '.next', 'dist', 'build',
        '.artifacts', 'venv', '.venv', '.pytest_cache', '.mypy_cache'
    }
    
    for file_path in workspace.rglob('*'):
        # Saltar directorios
        if file_path.is_dir():
            continue
        
        # Saltar si está en directorio excluido
        if any(excluded in file_path.parts for excluded in exclude_dirs):
            continue
        
        # Obtener ruta relativa
        relative_path = file_path.relative_to(workspace)
        
        try:
            # Leer contenido del archivo
            content = file_path.read_text(encoding='utf-8')
            files.append({
                'path': str(relative_path),
                'content': content
            })
            print(f"✓ Agregado: {relative_path}")
        except Exception as e:
            print(f"⚠️  Omitido {relative_path}: {e}")
    
    return files


async def ensure_repository(
    mcp_hub_url: str,
    owner: str,
    repo: str,
    description: str = None,
    private: bool = True,
    session_id: str = "manual-push"
) -> bool:
    """
    Asegura que el repositorio exista en GitHub.
    """
    try:
        from github_client import ensure_github_repository
        
        result = await ensure_github_repository(
            mcp_hub_url=mcp_hub_url,
            owner=owner,
            repo=repo,
            description=description or f"Project: {repo}",
            private=private,
            auto_init=True,
            session_id=session_id,
        )
        return True
    except Exception as e:
        error_msg = str(e).lower()
        if "already exists" in error_msg or "409" in error_msg:
            print(f"ℹ️  Repositorio ya existe: {owner}/{repo}")
            return True
        print(f"❌ Error creando repositorio: {e}")
        return False


async def push_to_github(
    mcp_hub_url: str,
    owner: str,
    repo: str,
    files: List[Dict[str, str]],
    branch: str = "main",
    commit_message: str = "Initial commit from AI Factory",
    session_id: str = "manual-push"
) -> bool:
    """
    Sube los archivos al repositorio de GitHub.
    """
    try:
        from github_client import push_code_to_github
        
        result = await push_code_to_github(
            mcp_hub_url=mcp_hub_url,
            owner=owner,
            repo=repo,
            branch_name=branch,
            commit_message=commit_message,
            files_to_commit=files,
            base_branch="main",
            session_id=session_id,
        )
        return True
    except Exception as e:
        print(f"❌ Error subiendo código: {e}")
        return False


async def main_async(project_id: str, github_owner: str, repo_name: str):
    """
    Función principal asíncrona para subir workspace a GitHub.
    """
    print("=" * 80)
    print("🚀 MANUAL GITHUB PUSH")
    print("=" * 80)
    print(f"Project ID: {project_id}")
    print(f"GitHub Owner: {github_owner}")
    print(f"Repository: {repo_name}")
    print("=" * 80)
    
    # 1. Verificar workspace
    workspace_dir = os.getenv("WORKSPACE_DIR", "/workspace")
    workspace_path = os.path.join(workspace_dir, project_id)
    
    if not os.path.exists(workspace_path):
        print(f"❌ Workspace no encontrado: {workspace_path}")
        return False
    
    print(f"\n📁 Workspace encontrado: {workspace_path}")
    
    # 2. Recolectar archivos
    print("\n📦 Recolectando archivos del workspace...")
    try:
        files = collect_workspace_files(workspace_path)
        print(f"\n✅ {len(files)} archivos recolectados")
        
        if not files:
            print("❌ No se encontraron archivos para subir")
            return False
        
        # Mostrar estadísticas
        total_size = sum(len(f['content'].encode('utf-8')) for f in files)
        print(f"📊 Tamaño total: {total_size / 1024:.2f} KB")
        
    except Exception as e:
        print(f"❌ Error recolectando archivos: {e}")
        return False
    
    # 3. Configurar MCP Hub
    mcp_hub_url = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
    print(f"\n🔗 MCP Hub URL: {mcp_hub_url}")
    
    # 4. Crear/verificar repositorio
    print(f"\n🛠️  Asegurando que el repositorio exista: {github_owner}/{repo_name}")
    repo_ok = await ensure_repository(
        mcp_hub_url=mcp_hub_url,
        owner=github_owner,
        repo=repo_name,
        description=f"Project generated by AI Factory - {project_id[:8]}",
        private=True
    )
    
    if not repo_ok:
        print("❌ No se pudo crear/verificar el repositorio")
        return False
    
    print("✅ Repositorio listo")
    
    # 5. Subir código
    print(f"\n⬆️  Subiendo {len(files)} archivos a GitHub...")
    push_ok = await push_to_github(
        mcp_hub_url=mcp_hub_url,
        owner=github_owner,
        repo=repo_name,
        files=files,
        commit_message=f"Code generated by AI Factory Developer Agent\n\nProject ID: {project_id}\nFiles: {len(files)}",
    )
    
    if not push_ok:
        print("❌ Error subiendo código")
        return False
    
    # 6. Éxito
    print("\n" + "=" * 80)
    print("✅ CÓDIGO SUBIDO EXITOSAMENTE")
    print(f"🔗 URL: https://github.com/{github_owner}/{repo_name}")
    print("=" * 80)
    return True


def main():
    """Función principal."""
    if len(sys.argv) < 4:
        print("Uso: python manual_github_push.py <project_id> <github_owner> <repo_name>")
        print("\nEjemplo:")
        print("  python manual_github_push.py b12ede39-bad1-46d0-8437-fb7ccb3ad77b tu-usuario nombre-repo")
        sys.exit(1)
    
    project_id = sys.argv[1]
    github_owner = sys.argv[2]
    repo_name = sys.argv[3]
    
    # Ejecutar función asíncrona
    success = asyncio.run(main_async(project_id, github_owner, repo_name))
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
