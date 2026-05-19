"""Jira integration module."""

import logging
from typing import Any, Dict, List

import httpx

from .analyzer import group_requirements_into_modules, generate_subtasks_for_story
from .exceptions import AtlassianIntegrationError

logger = logging.getLogger(__name__)


async def create_jira_from_structured_backlog(
    mcp_hub_url: str,
    project_key: str,
    project_name: str,
    deliverables: Dict[str, Any],
    session_id: str,
    vault_project_id: str | None = None,
    vault_user_id: str | None = None,
) -> Dict[str, Any]:
    """
    Crea backlog completo en Jira desde el backlog estructurado incremental.

    Esta función trabaja directamente con la estructura de epics creada
    durante el proceso de conversación incremental del Owner Agent.

    Estructura de entrada (deliverables["requirements_doc"]["epics"]):
    [
        {
            "name": "Epic Name",
            "description": "Epic description",
            "business_value": "Value proposition",
            "user_stories": [
                {
                    "title": "Story title",
                    "description": "Story description",
                    "acceptance_criteria": ["Criterion 1", "Criterion 2"],
                    "priority": "Alta/Media/Baja",
                    "estimate_story_points": 5,
                    "technical_tasks": [
                        {
                            "title": "Task title",
                            "description": "Task description",
                            "type": "Backend/Frontend/Database/DevOps/Testing",
                            "estimate_hours": 8
                        }
                    ]
                }
            ]
        }
    ]

    Args:
        mcp_hub_url: URL of MCP Hub service
        project_key: Jira project key (e.g., "PROJ")
        project_name: Nombre del proyecto
        deliverables: Agent deliverables con epics estructurados
        session_id: Session UUID para trazabilidad

    Returns:
        {
            "epics": [
                {
                    "epic_key": "PROJ-123",
                    "epic_url": "https://...",
                    "name": "Epic Name",
                    "stories": [...],
                    "stories_count": 5,
                    "subtasks_count": 15
                },
                ...
            ],
            "total_epics": 3,
            "total_stories": 15,
            "total_subtasks": 45,
            "success": True
        }

    Raises:
        AtlassianIntegrationError: Si la creación falla completamente
    """
    try:
        # PASO 1: Extraer epics del backlog estructurado
        # Las épicas pueden estar en requirements_doc["epics"] o en user_stories["epics"]
        requirements_doc = deliverables.get("requirements_doc", {})
        user_stories = deliverables.get("user_stories", {})
        epics_data = requirements_doc.get("epics") or user_stories.get("epics", [])
        overview = requirements_doc.get("summary", "")

        if not epics_data:
            logger.warning("⚠️  No epics found in structured backlog")
            return {
                "epics": [],
                "total_epics": 0,
                "total_stories": 0,
                "total_subtasks": 0,
                "success": False,
                "error": "No epics found in backlog"
            }

        logger.info(f"📊 Processing {len(epics_data)} epics from structured backlog...")
        
        # Log detallado de lo que viene del backlog
        total_stories_input = sum(len(epic.get("user_stories", [])) for epic in epics_data)
        total_tasks_input = sum(
            len(story.get("technical_tasks", []))
            for epic in epics_data
            for story in epic.get("user_stories", [])
        )
        logger.info(f"📋 Input backlog structure:")
        logger.info(f"  • Epics: {len(epics_data)}")
        logger.info(f"  • User Stories: {total_stories_input}")
        logger.info(f"  • Technical Tasks: {total_tasks_input}")

        # PASO 2: Transformar estructura de backlog incremental a formato MCP Jira
        # Mapeo: Epic → Epic, UserStory → Task, TechnicalTask → Subtask
        epics_structure = []

        for epic in epics_data:
            if not isinstance(epic, dict):
                continue

            epic_name = epic.get("name", "").strip()
            epic_desc = epic.get("description", "").strip()
            business_value = epic.get("business_value", "").strip()
            user_stories = epic.get("user_stories", [])

            # VALIDACIÓN: Usar nombre por defecto si está vacío (no saltar épicas)
            if not epic_name:
                epic_name = f"Épica sin nombre {len(epics_structure) + 1}"
                logger.warning(f"⚠️  Epic has empty name, using default: '{epic_name}'")

            # Construir descripción completa del epic con business value
            full_epic_desc = epic_desc
            if business_value:
                full_epic_desc = f"{epic_desc}\n\n**Valor de Negocio:** {business_value}"

            epic_structure = {
                "name": epic_name,
                "description": full_epic_desc,
                "tasks": []  # En Jira Next-Gen, "Task" mapea a user story
            }

            # PASO 3: Para cada user story, crear task con subtasks (technical tasks)
            for story in user_stories:
                if not isinstance(story, dict):
                    logger.warning(f"⚠️  Skipping invalid story (not a dict) in epic '{epic_name}'")
                    continue

                story_title = story.get("title", "").strip()
                story_desc = story.get("description", "").strip()
                acceptance_criteria = story.get("acceptance_criteria", [])
                priority = story.get("priority", "Media")
                story_points = story.get("estimate_story_points", 0)
                technical_tasks = story.get("technical_tasks", [])

                # VALIDACIÓN: Usar título por defecto si está vacío (no saltar historias)
                if not story_title:
                    story_title = f"Historia de usuario {len(epic_structure['tasks']) + 1}"
                    logger.warning(f"⚠️  Story has empty title in epic '{epic_name}', using default: '{story_title}'")

                # Construir descripción completa con criterios de aceptación
                full_story_desc = story_desc if story_desc else "Sin descripción"
                if acceptance_criteria:
                    full_story_desc += "\n\n**Criterios de Aceptación:**\n"
                    for idx, criterion in enumerate(acceptance_criteria, 1):
                        full_story_desc += f"{idx}. {criterion}\n"

                # Agregar metadatos
                full_story_desc += f"\n\n**Prioridad:** {priority}"
                full_story_desc += f"\n**Story Points:** {story_points}"

                # Crear subtasks desde technical_tasks
                subtasks = []
                for tech_task in technical_tasks:
                    if not isinstance(tech_task, dict):
                        logger.warning(f"⚠️  Skipping invalid technical task (not a dict) in story '{story_title}'")
                        continue

                    task_title = tech_task.get("title", "").strip()
                    task_desc = tech_task.get("description", "").strip()
                    task_type = tech_task.get("type", "General")
                    estimate_hours = tech_task.get("estimate_hours", 0)

                    # VALIDACIÓN: Usar título por defecto si está vacío (no saltar tareas técnicas)
                    if not task_title:
                        task_title = f"Tarea técnica {len(subtasks) + 1}"
                        logger.warning(f"⚠️  Technical task has empty title in story '{story_title}', using default: '{task_title}'")

                    # Formato: [Tipo] Título - Estimación
                    subtask_name = f"[{task_type}] {task_title}"
                    if estimate_hours > 0:
                        subtask_name += f" ({estimate_hours}h)"

                    subtask_full_desc = task_desc if task_desc else "Sin descripción"
                    if estimate_hours > 0:
                        subtask_full_desc += f"\n\n**Estimación:** {estimate_hours} horas"

                    subtasks.append({
                        "name": subtask_name[:100],  # Limitar longitud
                        "description": subtask_full_desc
                    })

                task_structure = {
                    "name": story_title[:100],  # Limitar longitud de summary
                    "description": full_story_desc,
                    "subtasks": subtasks
                }

                epic_structure["tasks"].append(task_structure)
                logger.debug(f"✅ Added story '{story_title}' to epic '{epic_name}' with {len(subtasks)} technical tasks")

            # SIEMPRE agregar épicas, incluso si no tienen historias (crear una historia por defecto)
            if not epic_structure["tasks"]:
                logger.warning(f"⚠️  Epic '{epic_name}' has no stories, creating default story")
                # Crear una historia por defecto para épicas sin historias
                epic_structure["tasks"].append({
                    "name": f"Historia por defecto - {epic_name}",
                    "description": f"Esta historia fue creada automáticamente porque la épica '{epic_name}' no tenía historias de usuario definidas.",
                    "subtasks": []
                })
            
            # SIEMPRE agregar la épica (garantiza correspondencia 1:1 con el backlog)
            epics_structure.append(epic_structure)
            logger.info(f"✅ Epic '{epic_name}' → {len(epic_structure['tasks'])} stories, {sum(len(t['subtasks']) for t in epic_structure['tasks'])} subtasks")

        logger.info(f"📋 Transformed backlog structure for Jira:")
        total_tasks_count = sum(len(e["tasks"]) for e in epics_structure)
        total_subtasks_count = sum(
            len(t["subtasks"])
            for e in epics_structure
            for t in e["tasks"]
        )
        logger.info(f"  • {len(epics_structure)} epics (input: {len(epics_data)}) ✅")
        logger.info(f"  • {total_tasks_count} user stories (tasks) (input: {total_stories_input})")
        logger.info(f"  • {total_subtasks_count} technical tasks (subtasks) (input: {total_tasks_input})")
        
        # Verificar que TODO se transformó correctamente
        if len(epics_structure) != len(epics_data):
            logger.error(f"❌ ERROR: {len(epics_data) - len(epics_structure)} epic(s) were lost in transformation!")
        elif len(epics_structure) == len(epics_data):
            logger.info(f"✅ All {len(epics_data)} epics preserved in transformation")
        
        # Nota: Las historias y tareas pueden tener valores por defecto, así que pueden ser más
        if total_tasks_count < total_stories_input:
            logger.warning(f"⚠️  {total_stories_input - total_tasks_count} user story/stories were lost (should not happen with defaults)")
        elif total_tasks_count >= total_stories_input:
            logger.info(f"✅ All {total_stories_input} user stories preserved (may have defaults added)")
        
        if total_subtasks_count < total_tasks_input:
            logger.warning(f"⚠️  {total_tasks_input - total_subtasks_count} technical task(s) were lost (should not happen with defaults)")
        elif total_subtasks_count >= total_tasks_input:
            logger.info(f"✅ All {total_tasks_input} technical tasks preserved (may have defaults added)")

        # PASO 4: Llamar a create_software_project (UNA SOLA LLAMADA)
        logger.info(f"\n🚀 Creating complete Jira backlog with create_software_project...")

        async with httpx.AsyncClient(timeout=1200.0) as client:  # 20 min timeout - allow large backlog creation (5 epics, 12+ stories, 59+ subtasks)
            # Prepare arguments for MCP call
            mcp_arguments = {
                "project_name": project_name,
                "confluence_space_key": "N/A",  # No crear Confluence aquí
                "jira_project_key": project_key,
                "epics": epics_structure,
                "description": overview or f"Proyecto creado por IA-Factory - Sesión {session_id[:8]}"
            }

            # Add vault credentials context if provided
            if vault_project_id:
                mcp_arguments["project_id"] = vault_project_id
            if vault_user_id:
                mcp_arguments["user_id"] = vault_user_id

            response = await client.post(
                f"{mcp_hub_url}/mcp/tools/call",
                json={
                    "name": "create_software_project",
                    "arguments": mcp_arguments
                }
            )

            response.raise_for_status()
            result = response.json()

            if not result.get("success"):
                error = result.get("error", "Unknown error")
                logger.error(f"❌ create_software_project failed: {error}")
                raise AtlassianIntegrationError(f"Failed to create Jira backlog: {error}")

            project_result = result.get("result", {})
            summary = project_result.get("summary", {})
            epics_list = project_result.get("epics", [])
            sprint_info = project_result.get("sprint", {})

            logger.info(f"✅ Jira backlog created successfully!")
            logger.info(f"  • Epics: {summary.get('epics', 0)}")
            logger.info(f"  • User Stories (Tasks): {summary.get('tasks', 0)}")
            logger.info(f"  • Technical Tasks (Subtasks): {summary.get('subtasks', 0)}")
            logger.info(f"  • Failed: {summary.get('failed', 0)}")
            
            # Log sprint information if created
            if sprint_info:
                logger.info(f"  • Sprint: {sprint_info.get('name')} (ID: {sprint_info.get('id')})")
                logger.info(f"    - Stories in sprint: {sprint_info.get('story_count', 0)}")
                logger.info(f"    - Board: {sprint_info.get('board_name')} (ID: {sprint_info.get('board_id')})")

        # PASO 5: Parsear resultado y adaptarlo al formato esperado
        created_epics = []
        total_stories = 0
        total_subtasks = 0

        for epic_data in epics_list:
            epic_key = epic_data.get("key", "")
            epic_url = epic_data.get("url", "")
            epic_name = epic_data.get("name", "")
            tasks = epic_data.get("tasks", [])

            # Procesar tasks (user stories) y subtasks (technical tasks)
            stories = []
            subtasks_count = 0

            for task in tasks:
                task_key = task.get("key", "")
                task_url = task.get("url", "")
                task_name = task.get("name", "")
                task_subtasks = task.get("subtasks", [])

                subtasks_count += len(task_subtasks)

                stories.append({
                    "key": task_key,
                    "url": task_url,
                    "summary": task_name,
                    "subtasks": len(task_subtasks),
                    "linked": True  # Ya está vinculado por create_software_project
                })

            created_epics.append({
                "epic_key": epic_key,
                "epic_url": epic_url,
                "name": epic_name,
                "stories": stories,
                "stories_count": len(stories),
                "subtasks_count": subtasks_count
            })

            total_stories += len(stories)
            total_subtasks += subtasks_count

        # Resultado final
        success = len(created_epics) > 0

        if success:
            logger.info(f"\n✅ Jira backlog integration completed:")
            logger.info(f"  • {len(created_epics)} épicas creadas")
            logger.info(f"  • {total_stories} historias de usuario creadas")
            logger.info(f"  • {total_subtasks} tareas técnicas creadas")
            if sprint_info:
                logger.info(f"  • Sprint: {sprint_info.get('name')} con {sprint_info.get('story_count', 0)} historias")
        else:
            logger.warning(f"\n⚠️  No epics were created")

        result_data = {
            "epics": created_epics,
            "total_epics": len(created_epics),
            "total_stories": total_stories,
            "total_subtasks": total_subtasks,
            "success": success
        }
        
        # Add sprint information if available
        if sprint_info:
            result_data["sprint"] = {
                "id": sprint_info.get("id"),
                "name": sprint_info.get("name"),
                "board_id": sprint_info.get("board_id"),
                "board_name": sprint_info.get("board_name"),
                "story_count": sprint_info.get("story_count", 0)
            }
        
        return result_data

    except httpx.HTTPStatusError as e:
        logger.error(f"❌ HTTP {e.response.status_code} error creating Jira backlog: {e}")
        raise AtlassianIntegrationError(f"HTTP {e.response.status_code}: {e}")
    except httpx.HTTPError as e:
        logger.error(f"❌ Network error creating Jira backlog: {e}")
        raise AtlassianIntegrationError(f"Network error: {e}")
    except Exception as e:
        logger.error(f"❌ Unexpected error creating Jira backlog: {e}", exc_info=True)
        raise AtlassianIntegrationError(f"Unexpected error: {e}")


async def create_jira_epics_and_stories(
    mcp_hub_url: str,
    project_key: str,
    project_name: str,
    deliverables: Dict[str, Any],
    session_id: str,
    vault_project_id: str | None = None,
    vault_user_id: str | None = None,
) -> Dict[str, Any]:
    """
    Crea múltiples épicas organizadas por módulos, historias de usuario y subtareas.
    
    NUEVA IMPLEMENTACIÓN: Usa create_software_project para crear toda la estructura
    de proyecto (épicas, historias y subtareas) en una sola llamada optimizada.
    
    Analiza los requisitos, los agrupa en módulos funcionales,
    y crea una épica para cada módulo con sus respectivas historias y subtareas.
    
    Args:
        mcp_hub_url: URL of MCP Hub service
        project_key: Jira project key (e.g., "PROJ")
        project_name: Nombre del proyecto
        deliverables: Agent deliverables con requirements_doc
        session_id: Session UUID para trazabilidad
    
    Returns:
        {
            "epics": [
                {
                    "epic_key": "PROJ-123",
                    "epic_url": "https://...",
                    "name": "Autenticación y Seguridad",
                    "stories": [...],
                    "stories_count": 5,
                    "subtasks_count": 15
                },
                ...
            ],
            "total_epics": 3,
            "total_stories": 15,
            "total_subtasks": 45,
            "success": True
        }
    
    Raises:
        AtlassianIntegrationError: Si la creación falla completamente
    """
    try:
        # PASO 1: Extraer requisitos del deliverables
        requirements_doc = deliverables.get("requirements_doc", {})
        requirements_text = requirements_doc.get("requirements", "")
        overview = requirements_doc.get("summary", "")
        
        requirements_list = [
            line.strip() 
            for line in requirements_text.split("\n") 
            if line.strip() and len(line.strip()) > 10
        ]
        
        if not requirements_list:
            logger.warning("⚠️  No valid requirements found")
            return {
                "epics": [],
                "total_epics": 0,
                "total_stories": 0,
                "total_subtasks": 0,
                "success": False,
                "error": "No requirements found"
            }
        
        logger.info(f"📊 Analyzing {len(requirements_list)} requirements...")
        
        # PASO 2: Agrupar requisitos en módulos/épicas y generar subtareas
        modules = group_requirements_into_modules(requirements_list, project_name)
        
        logger.info(f"📦 Grouped requirements into {len(modules)} modules/epics:")
        for module in modules:
            logger.info(f"  • {module['name']}: {len(module['stories'])} stories")
        
        # PASO 3: Construir estructura para create_software_project (NO CONFLUENCE aquí)
        # La documentación de Confluence se crea en confluence.py
        epics_structure = []
        
        for module in modules:
            epic_data = {
                "name": module["name"],
                "description": module["description"],
                "tasks": []  # Nota: en proyectos Next-Gen, "Task" = "Story"
            }
            
            # Para cada requisito (historia), generar estructura con subtareas
            for story_requirement in module["stories"]:
                clean_req = story_requirement.strip().lstrip("-•*123456789. ")
                
                # Generar subtareas automáticamente
                subtasks = generate_subtasks_for_story(clean_req)
                
                task_data = {
                    "name": clean_req[:100],  # Limitar longitud de summary
                    "description": clean_req,
                    "subtasks": [{"name": st} for st in subtasks]
                }
                
                epic_data["tasks"].append(task_data)
            
            epics_structure.append(epic_data)
        
        logger.info(f"📋 Project structure prepared:")
        total_tasks_count = sum(len(e["tasks"]) for e in epics_structure)
        total_subtasks_count = sum(
            len(t["subtasks"]) 
            for e in epics_structure 
            for t in e["tasks"]
        )
        logger.info(f"  • {len(epics_structure)} epics")
        logger.info(f"  • {total_tasks_count} tasks/stories")
        logger.info(f"  • {total_subtasks_count} subtasks")
        
        # PASO 4: Llamar a create_software_project (UNA SOLA LLAMADA)
        logger.info(f"\n🚀 Creating complete Jira structure with create_software_project...")
        
        async with httpx.AsyncClient(timeout=300.0) as client:  # 5 min timeout para proyectos grandes
            # Prepare arguments for MCP call
            mcp_arguments = {
                "project_name": project_name,
                "confluence_space_key": "N/A",  # No crear Confluence aquí
                "jira_project_key": project_key,
                "epics": epics_structure,
                "description": overview or f"Proyecto creado por IA-Factory - Sesión {session_id[:8]}"
            }

            # Add vault credentials context if provided
            if vault_project_id:
                mcp_arguments["project_id"] = vault_project_id
            if vault_user_id:
                mcp_arguments["user_id"] = vault_user_id

            response = await client.post(
                f"{mcp_hub_url}/mcp/tools/call",
                json={
                    "name": "create_software_project",
                    "arguments": mcp_arguments
                }
            )
            
            response.raise_for_status()
            result = response.json()
            
            if not result.get("success"):
                error = result.get("error", "Unknown error")
                logger.error(f"❌ create_software_project failed: {error}")
                raise AtlassianIntegrationError(f"Failed to create Jira structure: {error}")
            
            project_result = result.get("result", {})
            summary = project_result.get("summary", {})
            epics_list = project_result.get("epics", [])
            
            logger.info(f"✅ Jira structure created successfully!")
            logger.info(f"  • Epics: {summary.get('epics', 0)}")
            logger.info(f"  • Tasks: {summary.get('tasks', 0)}")
            logger.info(f"  • Subtasks: {summary.get('subtasks', 0)}")
            logger.info(f"  • Failed: {summary.get('failed', 0)}")
        
        # PASO 5: Parsear resultado y adaptarlo al formato esperado
        created_epics = []
        total_stories = 0
        total_subtasks = 0
        
        for epic_data in epics_list:
            epic_key = epic_data.get("key", "")
            epic_url = epic_data.get("url", "")
            epic_name = epic_data.get("name", "")
            tasks = epic_data.get("tasks", [])
            
            # Procesar tasks (historias) y subtasks
            stories = []
            subtasks_count = 0
            
            for task in tasks:
                task_key = task.get("key", "")
                task_url = task.get("url", "")
                task_name = task.get("name", "")
                task_subtasks = task.get("subtasks", [])
                
                subtasks_count += len(task_subtasks)
                
                stories.append({
                    "key": task_key,
                    "url": task_url,
                    "summary": task_name,
                    "subtasks": len(task_subtasks),
                    "linked": True  # Ya está vinculado por create_software_project
                })
            
            created_epics.append({
                "epic_key": epic_key,
                "epic_url": epic_url,
                "name": epic_name,
                "stories": stories,
                "stories_count": len(stories),
                "subtasks_count": subtasks_count
            })
            
            total_stories += len(stories)
            total_subtasks += subtasks_count
        
        # Resultado final
        success = len(created_epics) > 0
        
        if success:
            logger.info(f"\n✅ Jira integration completed:")
            logger.info(f"  • {len(created_epics)} épicas creadas")
            logger.info(f"  • {total_stories} historias de usuario creadas")
            logger.info(f"  • {total_subtasks} subtareas creadas")
        else:
            logger.warning(f"\n⚠️  No epics were created")
        
        return {
            "epics": created_epics,
            "total_epics": len(created_epics),
            "total_stories": total_stories,
            "total_subtasks": total_subtasks,
            "success": success
        }
    
    except httpx.HTTPStatusError as e:
        logger.error(f"❌ HTTP {e.response.status_code} error creating Jira issues: {e}")
        raise AtlassianIntegrationError(f"HTTP {e.response.status_code}: {e}")
    except httpx.HTTPError as e:
        logger.error(f"❌ Network error creating Jira issues: {e}")
        raise AtlassianIntegrationError(f"Network error: {e}")
    except Exception as e:
        logger.error(f"❌ Unexpected error creating Jira issues: {e}", exc_info=True)
        raise AtlassianIntegrationError(f"Unexpected error: {e}")

