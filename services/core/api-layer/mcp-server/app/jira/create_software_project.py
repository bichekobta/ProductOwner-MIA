"""Jira Create Software Project Tool (Orchestration).

MCP tool for creating complete software projects with Confluence documentation
and full Jira hierarchy (Epics, Tasks, Subtasks) in a single call.
"""

import logging
from typing import Any, Dict, List, Optional

from ..exceptions import JiraError, ReadOnlyModeError, ConfluenceError
from .client import get_jira_client_async
from ..confluence.client import get_confluence_client_async

logger = logging.getLogger("mcp-atlassian.jira.create_software_project")


async def create_software_project(
    project_name: str,
    confluence_space_key: str,
    jira_project_key: str,
    epics: List[Dict[str, Any]],
    description: str = "",
    read_only: bool = False,
    project_id: Optional[str] = None,
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Create a complete software project with Confluence + Jira structure.

    This is a high-level orchestration tool that creates:
    - 1 Confluence page with project overview
    - N Epics in Jira
    - M Tasks per Epic (linked to Epic)
    - K Subtasks per Task

    Args:
        project_name: Name of the project (e.g., "My E-commerce Platform")
        confluence_space_key: Confluence space key (e.g., "IAFACTORY")
        jira_project_key: Jira project key (e.g., "KAN")
        epics: List of epics with their tasks and subtasks
            [
                {
                    "name": "Epic Name",
                    "description": "Epic description",
                    "tasks": [
                        {
                            "name": "Task name",
                            "description": "Task description",
                            "subtasks": [
                                {"name": "Subtask name", "description": "..."}
                            ]
                        }
                    ]
                }
            ]
        description: Overall project description (optional)
        read_only: If True, will not actually create anything (dry-run)

    Returns:
        Dictionary with complete project structure:
        {
            "project_name": "...",
            "confluence_page": {"id": "...", "url": "..."},
            "epics": [
                {
                    "key": "KAN-X",
                    "name": "...",
                    "url": "...",
                    "tasks": [
                        {
                            "key": "KAN-Y",
                            "name": "...",
                            "subtasks": [
                                {"key": "KAN-Z", "name": "..."}
                            ]
                        }
                    ]
                }
            ],
            "summary": {
                "total_elements": 15,
                "confluence_pages": 1,
                "epics": 2,
                "tasks": 4,
                "subtasks": 8,
                "failed": 0
            }
        }

    Raises:
        ReadOnlyModeError: If server is in read-only mode
        JiraError: If project creation fails
    """
    # Check read-only mode
    if read_only:
        logger.warning(f"Read-only mode: Would create project '{project_name}'")
        raise ReadOnlyModeError(
            "Server is in read-only mode. Project creation is disabled."
        )

    # Validate inputs
    if not project_name or not project_name.strip():
        raise JiraError("project_name is required")
    
    # confluence_space_key puede ser "N/A" para indicar que no se cree página
    should_create_confluence = (
        confluence_space_key and 
        confluence_space_key.strip() and 
        confluence_space_key.strip().upper() != "N/A"
    )
    
    if not jira_project_key or not jira_project_key.strip():
        raise JiraError("jira_project_key is required")
    
    if not epics or len(epics) == 0:
        raise JiraError("At least one epic is required")
    
    # Verificar si debemos crear Confluence
    skip_confluence = confluence_space_key.strip().upper() == "N/A"

    # Initialize counters
    summary = {
        "total_elements": 0,
        "confluence_pages": 0,
        "epics": 0,
        "tasks": 0,
        "subtasks": 0,
        "failed": 0,
    }
    
    result = {
        "project_name": project_name,
        "confluence_page": None,
        "epics": [],
        "summary": summary,
    }

    try:
        # Step 1: Create Confluence page (SOLO si should_create_confluence=True)
        # NOTA: NO creamos espacios aquí. El espacio debe ser creado por el Owner Agent cuando termina.
        # Este método solo crea páginas en espacios existentes.
        if should_create_confluence:
            # Use vault credentials if project_id or user_id provided
            confluence_client = await get_confluence_client_async(
                project_id=project_id,
                user_id=user_id
            )
            
            # Verificar que el espacio existe (NO crear si no existe)
            original_space_key = confluence_space_key.strip().upper()
            logger.info(f"Verifying Confluence space exists: {original_space_key}")
            space_exists = await confluence_client.space_exists(original_space_key)
            
            if not space_exists:
                logger.warning(
                    f"⚠️  Confluence space '{original_space_key}' does not exist. "
                    f"Skipping Confluence page creation. "
                    f"The space should be created by Owner Agent when completing."
                )
                should_create_confluence = False
            else:
                logger.info(f"✅ Confluence space '{original_space_key}' exists, proceeding with page creation")
            
            if should_create_confluence:
                logger.info(f"Creating Confluence page for project: {project_name} in space: {original_space_key}")
                
                # Verify permissions before attempting to create page
                can_create, permission_error = await confluence_client.can_create_pages(original_space_key)
                
                if not can_create and permission_error:
                    logger.error(f"❌ Permission check failed: {permission_error}")
                    result["confluence_page"] = None
                    result["confluence_error"] = permission_error
                    logger.warning(f"⚠️  Skipping Confluence page creation due to permission issue: {permission_error}")
                    logger.warning(f"⚠️  Continuing with Jira project creation despite Confluence permission issue")
                else:
                    # Build Confluence page content
                    page_content = f"<h1>{project_name} - Project Overview</h1>"
                    
                    if description:
                        page_content += f"<p>{description}</p>"
                    
                    page_content += "<h2>Project Structure</h2>"
                    page_content += "<h3>Epics</h3><ul>"
                    
                    for epic in epics:
                        epic_name = epic.get("name", "Unnamed Epic")
                        page_content += f"<li><strong>{epic_name}</strong>"
                        tasks = epic.get("tasks", [])
                        if tasks:
                            page_content += "<ul>"
                            for task in tasks:
                                task_name = task.get("name", "Unnamed Task")
                                page_content += f"<li>{task_name}</li>"
                            page_content += "</ul>"
                        page_content += "</li>"
                    
                    page_content += "</ul>"
                    page_content += f"<p><em>Created via MCP Atlassian - {len(epics)} Epic(s)</em></p>"
                    
                    # Create page - use the same client instance to ensure same credentials
                    try:
                        page_result = await confluence_client.create_page(
                            space_key=original_space_key,
                            title=f"{project_name} - Project Overview",
                            content=page_content,
                        )
                        
                        result["confluence_page"] = {
                            "id": page_result.get("id"),
                            "title": page_result.get("title"),
                            "url": page_result.get("url"),
                        }
                        summary["confluence_pages"] += 1
                        logger.info(f"✅ Confluence page created")
                    except ConfluenceError as e:
                        error_msg = str(e)
                        logger.error(f"❌ Failed to create Confluence page: {error_msg}")
                        # Don't fail the entire operation, just log the error
                        result["confluence_page"] = None
                        result["confluence_error"] = error_msg
                        logger.warning(f"⚠️  Continuing with Jira project creation despite Confluence page failure")
            else:
                logger.info(f"Skipping Confluence page creation (space creation failed or confluence_space_key='N/A')")
        else:
            logger.info(f"Skipping Confluence page creation (confluence_space_key='N/A')")

        # Step 2: Verify/Create Jira project before creating Epics
        # Use vault credentials if project_id or user_id provided
        jira_client = await get_jira_client_async(
            project_id=project_id,
            user_id=user_id
        )
        
        # Find unique project key (will use original if available, or generate unique one)
        original_key = jira_project_key.strip().upper()
        logger.info(f"Finding unique project key for: {original_key} (project: {project_name})")
        
        unique_project_key = await jira_client.find_unique_project_key(
            base_key=original_key,
            project_name=project_name
        )
        
        # Update jira_project_key if it changed
        if unique_project_key != original_key:
            logger.info(f"Using unique project key: {unique_project_key} (original: {original_key})")
            jira_project_key = unique_project_key
        
        # Verify that the Jira project exists, create if it doesn't
        project_key_upper = unique_project_key
        logger.info(f"Verifying Jira project exists: {project_key_upper}")
        
        project_exists = await jira_client.project_exists(project_key_upper)
        
        if not project_exists:
            logger.info(f"Project '{project_key_upper}' does not exist. Creating it...")
            try:
                # Use Scrum template for software projects
                created_project = await jira_client.create_project(
                    project_key=project_key_upper,
                    project_name=project_name,
                    project_type="software",
                    project_template_key="com.pyxis.greenhopper.jira:gh-scrum-template",
                    description=description or f"Project created by IA-Factory: {project_name}",
                )
                logger.info(
                    f"✅ Jira project created successfully: {created_project.get('key')} - {created_project.get('name')}"
                )
            except Exception as e:
                error_msg = f"Failed to create Jira project '{project_key_upper}': {str(e)}"
                logger.error(error_msg)
                raise JiraError(error_msg)
        else:
            logger.info(f"✅ Jira project '{project_key_upper}' already exists")
        
        # Step 3: Get issue types once (cache for performance)
        issue_types = await jira_client.get_issue_types(jira_project_key.strip().upper())
        has_epic_type = any(
            it.get("hierarchy_level") == 1 and not it.get("subtask", False)
            for it in issue_types
        )
        
        # Step 4: Create Epics and their Tasks/Subtasks
        for epic_data in epics:
            epic_name = epic_data.get("name", "Unnamed Epic")
            epic_description = epic_data.get("description", "")
            
            logger.info(f"Creating Epic: {epic_name}")
            
            # Create Epic
            epic_result = await jira_client.create_epic(
                project_key=jira_project_key.strip().upper(),
                summary=f"Epic: {epic_name}",
                description=epic_description,
            )
            
            epic_key = epic_result.get("key")
            summary["epics"] += 1
            summary["total_elements"] += 1
            
            logger.info(f"✅ Epic created: {epic_key}")
            
            epic_response = {
                "key": epic_key,
                "name": epic_name,
                "url": epic_result.get("url"),
                "tasks": [],
            }
            
            # Create Stories (User Stories) for this Epic
            tasks = epic_data.get("tasks", [])
            for task_data in tasks:
                task_name = task_data.get("name", "Unnamed Story")
                task_description = task_data.get("description", "")
                
                logger.info(f"  Creating Story: {task_name}")
                
                # Create Story (Historia de Usuario)
                task_result = await jira_client.create_story(
                    project_key=jira_project_key.strip().upper(),
                    summary=task_name,
                    description=task_description,
                )
                
                task_key = task_result.get("key")
                summary["tasks"] += 1
                summary["total_elements"] += 1
                
                logger.info(f"  ✅ Story created: {task_key}")
                
                # Link Story to Epic using the appropriate field
                # Only attempt linking if the project has Epic issue type enabled
                if has_epic_type:
                    try:
                        # Use the JiraClient's link_task_to_epic method which handles field detection
                        link_success = await jira_client.link_task_to_epic(
                            task_key=task_key,
                            epic_key=epic_key
                        )
                        
                        if link_success:
                            logger.info(f"  ✅ Story linked to Epic: {task_key} → {epic_key}")
                        else:
                            logger.warning(f"  ⚠️ Could not link Story {task_key} to Epic {epic_key} (epic link field not found)")
                    except Exception as e:
                        logger.warning(f"  ⚠️ Failed to link Story {task_key} to Epic {epic_key}: {str(e)}")
                        # Don't fail the entire operation, just log the warning
                else:
                    logger.info(f"  ℹ️  Epic issue type not available - Story {task_key} created without Epic link")
                
                task_response = {
                    "key": task_key,
                    "name": task_name,
                    "url": task_result.get("url"),
                    "subtasks": [],
                }
                
                # Create Subtasks for this Task
                subtasks = task_data.get("subtasks", [])
                for subtask_data in subtasks:
                    subtask_name = subtask_data.get("name", "Unnamed Subtask")
                    subtask_description = subtask_data.get("description", "")
                    
                    # Extract role/type from subtask name if present (format: [Role] Task name)
                    # or from subtask_data if available
                    subtask_role = None
                    if "[" in subtask_name and "]" in subtask_name:
                        # Extract role from name format: [Backend] Task name
                        role_end = subtask_name.index("]")
                        subtask_role = subtask_name[1:role_end].strip()
                    elif "type" in subtask_data:
                        # Use type field if available
                        subtask_role = subtask_data.get("type")
                    
                    # Build labels list with role
                    # IMPORTANTE: Jira no permite espacios en labels, reemplazar por guiones
                    subtask_labels = []
                    if subtask_role:
                        # Normalizar label: reemplazar espacios por guiones, eliminar caracteres especiales
                        normalized_label = subtask_role.replace(" ", "-").replace("_", "-")
                        # Eliminar caracteres no permitidos (solo alfanuméricos y guiones)
                        normalized_label = "".join(c for c in normalized_label if c.isalnum() or c == "-")
                        # Evitar guiones múltiples consecutivos
                        while "--" in normalized_label:
                            normalized_label = normalized_label.replace("--", "-")
                        # Eliminar guiones al inicio y final
                        normalized_label = normalized_label.strip("-")
                        
                        if normalized_label:
                            subtask_labels.append(normalized_label)
                    
                    # Log con label normalizada si existe
                    label_info = f" [Label: {subtask_labels[0]}]" if subtask_labels else ""
                    logger.info(f"    Creating Subtask: {subtask_name}{label_info}")
                    
                    # Create Subtask with labels
                    subtask_result = await jira_client.create_subtask(
                        parent_key=task_key,
                        summary=subtask_name,
                        description=subtask_description,
                        labels=subtask_labels if subtask_labels else None,
                    )
                    
                    subtask_key = subtask_result.get("key")
                    summary["subtasks"] += 1
                    summary["total_elements"] += 1
                    
                    logger.info(f"    ✅ Subtask created: {subtask_key}{label_info}")
                    
                    task_response["subtasks"].append({
                        "key": subtask_key,
                        "name": subtask_name,
                        "url": subtask_result.get("url"),
                        "role": subtask_role,
                    })
                
                epic_response["tasks"].append(task_response)
            
            result["epics"].append(epic_response)
        
        # Step 5: Find existing Sprint 1 (from template) and add all tasks to it
        logger.info(f"🏃 Looking for existing Sprint 1 and adding all tasks...")
        try:
            # Get boards for the project
            boards = await jira_client.get_boards(jira_project_key.strip().upper())
            
            if boards and len(boards) > 0:
                # Use the first board (usually the default Scrum board)
                board_id = boards[0].get("id")
                board_name = boards[0].get("name")
                logger.info(f"Found board: {board_name} (ID: {board_id})")
                
                # Get existing sprints from the board
                sprints = await jira_client.get_sprints(board_id)
                
                # Look for Sprint 1 (or any sprint in "future" state)
                sprint_1 = None
                for sprint in sprints:
                    if sprint.get("name") == "Sprint 1" or sprint.get("state") == "future":
                        sprint_1 = sprint
                        break
                
                if not sprint_1 and len(sprints) > 0:
                    # If no "Sprint 1" found, use the first available sprint
                    sprint_1 = sprints[0]
                
                if sprint_1:
                    sprint_id = sprint_1.get("id")
                    sprint_name = sprint_1.get("name")
                    sprint_state = sprint_1.get("state")
                    logger.info(f"✅ Found existing sprint: {sprint_name} (ID: {sprint_id}, State: {sprint_state})")
                    
                    # Collect all story keys (tasks) to add to sprint
                    all_story_keys = []
                    for epic in result["epics"]:
                        for task in epic.get("tasks", []):
                            all_story_keys.append(task.get("key"))
                    
                    # Add all stories to the sprint
                    if all_story_keys:
                        await jira_client.add_issues_to_sprint(
                            sprint_id=sprint_id,
                            issue_keys=all_story_keys,
                        )
                        logger.info(f"✅ Added {len(all_story_keys)} stories to {sprint_name}")
                        
                        # Optionally start the sprint if it's in "future" state
                        if sprint_state == "future":
                            try:
                                logger.info(f"🚀 Starting {sprint_name}...")
                                started_sprint = await jira_client.start_sprint(sprint_id=sprint_id)
                                sprint_state = started_sprint.get("state")
                                logger.info(f"✅ {sprint_name} started successfully (State: {sprint_state})")
                            except Exception as start_error:
                                logger.warning(f"⚠️  Could not start sprint: {str(start_error)}")
                                logger.info("Sprint remains in 'future' state - can be started manually")
                        
                        # Add sprint info to result
                        result["sprint"] = {
                            "id": sprint_id,
                            "name": sprint_name,
                            "state": sprint_state,
                            "board_id": board_id,
                            "board_name": board_name,
                            "story_count": len(all_story_keys),
                        }
                    else:
                        logger.warning("⚠️  No stories to add to sprint")
                else:
                    logger.warning("⚠️  No sprints found in board, tasks created without sprint assignment")
            else:
                logger.warning("⚠️  No boards found for project, skipping sprint assignment")
                
        except Exception as e:
            logger.warning(f"⚠️  Failed to assign tasks to sprint: {str(e)}")
            logger.warning("Continuing without sprint - tasks created successfully")
            # Don't fail the entire operation if sprint assignment fails
        
        logger.info(f"✅ Project '{project_name}' created successfully!")
        logger.info(f"   Total elements: {summary['total_elements']}")
        logger.info(f"   Epics: {summary['epics']}, Tasks: {summary['tasks']}, Subtasks: {summary['subtasks']}")
        
        return result

    except Exception as e:
        summary["failed"] += 1
        logger.error(f"Failed to create project '{project_name}': {str(e)}")
        raise JiraError(f"Failed to create project: {str(e)}")


# Tool metadata for MCP registration
TOOL_NAME = "create_software_project"
TOOL_DESCRIPTION = "Create a complete software project with Confluence documentation and full Jira hierarchy (Epics → Tasks → Subtasks) in a single call"
TOOL_PARAMETERS = [
    {
        "name": "project_name",
        "type": "string",
        "description": "Name of the project (e.g., 'My E-commerce Platform')",
        "required": True,
    },
    {
        "name": "confluence_space_key",
        "type": "string",
        "description": "Confluence space key where the project documentation will be created (e.g., 'IAFACTORY')",
        "required": True,
    },
    {
        "name": "jira_project_key",
        "type": "string",
        "description": "Jira project key where issues will be created (e.g., 'KAN')",
        "required": True,
    },
    {
        "name": "epics",
        "type": "array",
        "description": "List of epics with their tasks and subtasks. Each epic should have: name, description (optional), tasks (array of {name, description, subtasks})",
        "required": True,
    },
    {
        "name": "description",
        "type": "string",
        "description": "Overall project description (optional)",
        "required": False,
    },
]

