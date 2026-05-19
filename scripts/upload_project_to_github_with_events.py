#!/usr/bin/env python3
"""
Script para subir manualmente el proyecto a GitHub con emisión de eventos al frontend.

Este script:
1. Obtiene las credenciales de GitHub desde el vault
2. Sube el código a GitHub
3. Emite eventos SSE al frontend para mostrar el progreso
4. Actualiza el workspace del developer con la información de GitHub

Uso:
    python upload_project_to_github_with_events.py \
        --workspace /workspace/b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
        --project-id <project_id> \
        --user-id <user_id> \
        --session-id <session_id> \
        --repo-name cattle-management-system

O desde el directorio del workspace:
    cd /home/apiux-dev-ia/apps/ai-factory-dev
    python scripts/upload_project_to_github_with_events.py \
        --workspace workspace/b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
        --project-id b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \
        --session-id <session_id>
"""

import argparse
import asyncio
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import httpx

# Agregar path del proyecto
script_dir = Path(__file__).parent
sys.path.insert(0, str(script_dir.parent / "services" / "shared" / "github-client"))

try:
    from github_client import (
        GitHubIntegrationError,
        ensure_github_repository,
        push_code_to_github,
    )
except ImportError as e:
    print("❌ Error: No se pueden importar las dependencias de github_client")
    print(f"   Error: {e}")
    print("\n💡 Ejecuta el script desde dentro del contenedor Docker")
    sys.exit(1)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Configuración de servicios
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8202")
MCP_HUB_URL = os.getenv("MCP_HUB_URL", "http://mcp-hub:8001")
VAULT_URL = os.getenv("VAULT_URL", "http://vault:8205")


class GitHubUploader:
    """Clase para manejar la subida a GitHub con emisión de eventos."""

    def __init__(
        self,
        workspace_path: str,
        project_id: str,
        user_id: str,
        session_id: str,
        repo_name: Optional[str] = None,
        branch_name: str = "main",
    ):
        self.workspace_path = Path(workspace_path).resolve()
        self.project_id = project_id
        self.user_id = user_id
        self.session_id = session_id
        self.repo_name = repo_name or self.workspace_path.name
        self.branch_name = branch_name
        self.github_owner = None
        self.github_token = None

    async def emit_event(
        self, event: str, data: Dict[str, Any], agent: str = "developer"
    ) -> None:
        """Emite un evento SSE al frontend a través del orchestrator."""
        try:
            payload = {
                "agent": agent,
                "event": event,
                "session_id": self.session_id,
                "timestamp": datetime.utcnow().isoformat(),
                "data": data,
            }

            async with httpx.AsyncClient(timeout=5.0) as client:
                # Emitir evento a través del endpoint interno del orchestrator
                response = await client.post(
                    f"{ORCHESTRATOR_URL}/v1/orchestrator/internal/emit",
                    json=payload,
                )
                if response.status_code == 200:
                    logger.info(f"✅ Evento emitido: {event}")
                else:
                    logger.warning(
                        f"⚠️ Error al emitir evento {event}: {response.status_code}"
                    )
        except Exception as e:
            logger.warning(f"⚠️ No se pudo emitir evento {event}: {e}")

    async def get_github_credentials(self) -> tuple[str, str]:
        """Obtiene las credenciales de GitHub desde el vault."""
        logger.info("🔐 Obteniendo credenciales de GitHub desde el vault...")

        await self.emit_event(
            "developer.github_auth_started",
            {
                "type": "status",
                "targetArea": "chat",
                "content": "🔐 Obteniendo credenciales de GitHub...",
            },
        )

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                # Obtener credenciales del vault
                response = await client.get(
                    f"{VAULT_URL}/v1/vault/credentials",
                    params={
                        "project_id": self.project_id,
                        "user_id": self.user_id,
                        "type": "github",
                    },
                )

                if response.status_code != 200:
                    raise ValueError(
                        f"No se pudieron obtener las credenciales de GitHub: {response.status_code}"
                    )

                creds = response.json()
                token = creds.get("token")
                username = creds.get("username")

                if not token or not username:
                    raise ValueError(
                        "Las credenciales de GitHub están incompletas (falta token o username)"
                    )

                logger.info(f"✅ Credenciales obtenidas para usuario: {username}")
                return username, token

        except Exception as e:
            await self.emit_event(
                "developer.github_auth_failed",
                {
                    "type": "status",
                    "targetArea": "chat",
                    "content": f"❌ Error al obtener credenciales: {str(e)}",
                },
            )
            raise

    async def collect_files(self) -> List[Dict[str, str]]:
        """Recopila todos los archivos del workspace."""
        logger.info(f"📁 Escaneando workspace: {self.workspace_path}")

        await self.emit_event(
            "developer.scanning_workspace",
            {
                "type": "status",
                "targetArea": "chat",
                "content": f"📁 Escaneando workspace: {self.workspace_path.name}...",
            },
        )

        exclude_dirs = [
            ".artifacts",
            ".git",
            "__pycache__",
            ".pytest_cache",
            "node_modules",
            "venv",
            "env",
            "dist",
            "build",
            ".idea",
            ".vscode",
        ]

        files_to_upload = []

        for root, dirs, files in os.walk(self.workspace_path):
            dirs[:] = [d for d in dirs if d not in exclude_dirs]

            for file in files:
                if file.startswith(".") and file not in [
                    ".gitignore",
                    ".env.example",
                ]:
                    continue

                file_path = Path(root) / file

                try:
                    relative_path = file_path.relative_to(self.workspace_path)
                    relative_path_str = str(relative_path).replace("\\", "/")

                    with open(file_path, "r", encoding="utf-8") as f:
                        content = f.read()

                    files_to_upload.append(
                        {"path": relative_path_str, "content": content}
                    )

                except UnicodeDecodeError:
                    logger.debug(f"Skipping binary file: {file_path}")
                    continue
                except Exception as e:
                    logger.warning(f"Error reading {file_path}: {e}")
                    continue

        logger.info(f"📦 {len(files_to_upload)} archivos listos para subir")
        return files_to_upload

    async def ensure_repository(self) -> None:
        """Asegura que el repositorio existe en GitHub."""
        logger.info(f"📋 Verificando repositorio {self.github_owner}/{self.repo_name}...")

        await self.emit_event(
            "developer.repository_check",
            {
                "type": "status",
                "targetArea": "chat",
                "content": f"📋 Verificando repositorio {self.github_owner}/{self.repo_name}...",
            },
        )

        try:
            result = await ensure_github_repository(
                mcp_hub_url=MCP_HUB_URL,
                owner=self.github_owner,
                repo=self.repo_name,
                description=f"Cattle Management System - Generated by AI Factory",
                private=True,
                auto_init=True,
                project_id=self.project_id,
                user_id=self.user_id,
                session_id=self.session_id,
            )

            if result.get("created"):
                logger.info(f"✅ Repositorio creado: https://github.com/{self.github_owner}/{self.repo_name}")
                await self.emit_event(
                    "developer.repository_created",
                    {
                        "type": "message",
                        "targetArea": "chat",
                        "content": f"✅ Repositorio creado: https://github.com/{self.github_owner}/{self.repo_name}",
                    },
                )
            else:
                logger.info(f"ℹ️ Repositorio ya existe: https://github.com/{self.github_owner}/{self.repo_name}")
                await self.emit_event(
                    "developer.repository_exists",
                    {
                        "type": "message",
                        "targetArea": "chat",
                        "content": f"ℹ️ Repositorio ya existe: https://github.com/{self.github_owner}/{self.repo_name}",
                    },
                )

        except Exception as e:
            logger.warning(f"⚠️ Error verificando repositorio: {e}")
            # Continuar de todas formas

    async def push_to_github(self, files_to_commit: List[Dict[str, str]]) -> Dict[str, Any]:
        """Sube los archivos a GitHub."""
        commit_message = f"feat: Upload cattle management system\n\n- {len(files_to_commit)} files\n- Generated by AI Factory\n- Project ID: {self.project_id}"

        logger.info(f"🚀 Subiendo {len(files_to_commit)} archivos a GitHub...")

        await self.emit_event(
            "developer.pushing_to_github",
            {
                "type": "status",
                "targetArea": "chat",
                "content": f"🚀 Subiendo {len(files_to_commit)} archivos a GitHub...",
            },
        )

        result = await push_code_to_github(
            mcp_hub_url=MCP_HUB_URL,
            owner=self.github_owner,
            repo=self.repo_name,
            branch_name=self.branch_name,
            commit_message=commit_message,
            files_to_commit=files_to_commit,
            base_branch="main",
            session_id=self.session_id,
            project_id=self.project_id,
            user_id=self.user_id,
        )

        if not result.get("success"):
            raise GitHubIntegrationError(
                f"Push failed: {result.get('errors', ['Unknown error'])}"
            )

        return result

    async def emit_finalizer_completed(self, push_result: Dict[str, Any], files_count: int) -> None:
        """Emite el evento finalizer_completed con la información de GitHub."""
        logger.info("📤 Emitiendo evento finalizer_completed al frontend...")

        finalizer_payload = {
            "type": "status",
            "targetArea": "visual",
            "success": True,
            "vcs": "github",
            "branch": self.branch_name,
            "repository": f"{self.github_owner}/{self.repo_name}",
            "files_count": files_count,
            "branch_url": push_result.get("branch_url"),
            "commit_sha": push_result.get("commit_sha"),
            "pr_created": False,
        }

        await self.emit_event("developer.finalizer_completed", finalizer_payload)

        # También emitir un mensaje al chat
        await self.emit_event(
            "developer.github_upload_success",
            {
                "type": "message",
                "targetArea": "chat",
                "content": f"✅ Código subido exitosamente a GitHub!\n\n"
                f"📦 Repositorio: https://github.com/{self.github_owner}/{self.repo_name}\n"
                f"🌿 Branch: {self.branch_name}\n"
                f"🔗 URL: {push_result.get('branch_url')}\n"
                f"📝 Commit: {push_result.get('commit_sha', 'N/A')[:7]}\n"
                f"📄 Archivos: {files_count}",
            },
        )

    async def run(self) -> None:
        """Ejecuta el proceso completo de subida a GitHub."""
        try:
            logger.info("=" * 80)
            logger.info("🚀 Iniciando subida manual a GitHub con eventos al frontend")
            logger.info("=" * 80)
            logger.info(f"📁 Workspace: {self.workspace_path}")
            logger.info(f"🆔 Project ID: {self.project_id}")
            logger.info(f"👤 User ID: {self.user_id}")
            logger.info(f"📡 Session ID: {self.session_id}")
            logger.info(f"📦 Repo: {self.repo_name}")
            logger.info("=" * 80)

            # Paso 1: Obtener credenciales
            self.github_owner, self.github_token = await self.get_github_credentials()

            # Paso 2: Recopilar archivos
            files_to_commit = self.collect_files()

            if not files_to_commit:
                raise ValueError("No se encontraron archivos para subir")

            # Paso 3: Asegurar repositorio
            await self.ensure_repository()

            # Paso 4: Subir a GitHub
            push_result = await self.push_to_github(files_to_commit)

            # Paso 5: Emitir evento finalizer_completed
            await self.emit_finalizer_completed(push_result, len(files_to_commit))

            logger.info("\n" + "=" * 80)
            logger.info("✅ ¡Subida exitosa!")
            logger.info("=" * 80)
            logger.info(f"📦 Repositorio: https://github.com/{self.github_owner}/{self.repo_name}")
            logger.info(f"🌿 Branch: {self.branch_name}")
            logger.info(f"🔗 URL: {push_result.get('branch_url')}")
            logger.info(f"📝 Commit: {push_result.get('commit_sha', 'N/A')}")
            logger.info(f"📄 Archivos: {len(files_to_commit)}")
            logger.info("=" * 80)

        except Exception as e:
            logger.error(f"\n❌ Error durante la subida: {e}", exc_info=True)

            # Emitir evento de error
            await self.emit_event(
                "developer.finalizer_failed",
                {
                    "type": "status",
                    "targetArea": "chat",
                    "vcs": "github",
                    "error": str(e),
                    "content": f"❌ Error al subir a GitHub: {str(e)}",
                },
            )
            raise


async def main_async(args):
    """Función principal asíncrona."""
    uploader = GitHubUploader(
        workspace_path=args.workspace,
        project_id=args.project_id,
        user_id=args.user_id,
        session_id=args.session_id,
        repo_name=args.repo_name,
        branch_name=args.branch,
    )

    await uploader.run()


def main():
    """Función principal del script."""
    parser = argparse.ArgumentParser(
        description="Sube el proyecto a GitHub con emisión de eventos al frontend",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  # Desde dentro del contenedor
  python upload_project_to_github_with_events.py \\
    --workspace /workspace/b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \\
    --project-id b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \\
    --user-id user-123 \\
    --session-id sess-456 \\
    --repo-name cattle-management

  # Desde el host
  docker exec -it ia-factory-developer-agent python /scripts/upload_project_to_github_with_events.py \\
    --workspace /workspace/b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \\
    --project-id b20c8cfb-240d-4fb7-9c0c-ea7f0e9f062f \\
    --session-id sess-456
        """
    )

    parser.add_argument(
        "--workspace",
        type=str,
        required=True,
        help="Ruta del workspace a subir",
    )
    parser.add_argument(
        "--project-id",
        type=str,
        required=True,
        help="ID del proyecto (para obtener credenciales del vault)",
    )
    parser.add_argument(
        "--user-id",
        type=str,
        default="manual-upload",
        help="ID del usuario (default: manual-upload)",
    )
    parser.add_argument(
        "--session-id",
        type=str,
        required=True,
        help="ID de la sesión (para emitir eventos SSE al frontend)",
    )
    parser.add_argument(
        "--repo-name",
        type=str,
        default=None,
        help="Nombre del repositorio (default: nombre del workspace)",
    )
    parser.add_argument(
        "--branch",
        type=str,
        default="main",
        help="Nombre de la rama (default: main)",
    )

    args = parser.parse_args()

    # Validar que el workspace existe
    workspace_path = Path(args.workspace)
    if not workspace_path.exists():
        logger.error(f"❌ El workspace no existe: {workspace_path}")
        sys.exit(1)

    # Ejecutar
    try:
        asyncio.run(main_async(args))
        sys.exit(0)
    except KeyboardInterrupt:
        logger.info("\n⚠️ Operación cancelada por el usuario")
        sys.exit(130)
    except Exception as e:
        logger.error(f"\n❌ Error fatal: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
