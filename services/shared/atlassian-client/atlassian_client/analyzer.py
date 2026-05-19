"""Requirement analysis and module grouping."""

from typing import Any, Dict, List


def group_requirements_into_modules(requirements: List[str], project_name: str) -> List[Dict[str, Any]]:
    """
    Analiza requisitos y los agrupa en módulos/épicas lógicas.
    
    Esta es una versión simplificada que agrupa por keywords.
    En el futuro puede mejorarse con LLM para análisis semántico.
    
    Args:
        requirements: Lista de requisitos funcionales
        project_name: Nombre del proyecto
    
    Returns:
        Lista de módulos con formato:
        [
            {
                "name": "Autenticación y Seguridad",
                "description": "Gestión de usuarios, login, permisos",
                "keywords": ["login", "auth", "usuario", "seguridad"],
                "stories": ["Historia 1", "Historia 2"]
            },
            ...
        ]
    """
    # Definición de módulos comunes con sus keywords
    module_templates = [
        {
            "name": "Autenticación y Seguridad",
            "description": "Gestión de usuarios, login, registro y control de acceso",
            "keywords": ["login", "auth", "autenticación", "usuario", "registro", "contraseña", "sesión", "permiso", "rol", "seguridad", "token"]
        },
        {
            "name": "Gestión de Usuarios",
            "description": "CRUD de usuarios, perfiles y administración",
            "keywords": ["usuario", "perfil", "admin", "cuenta", "gestión de usuarios", "editar usuario"]
        },
        {
            "name": "Dashboard y Visualización",
            "description": "Paneles de control, métricas y visualización de datos",
            "keywords": ["dashboard", "panel", "gráfico", "reporte", "visualización", "métrica", "kpi", "estadística"]
        },
        {
            "name": "API y Servicios Backend",
            "description": "Endpoints REST, integración y servicios backend",
            "keywords": ["api", "endpoint", "servicio", "backend", "integración", "webhook", "rest"]
        },
        {
            "name": "Base de Datos y Persistencia",
            "description": "Modelos de datos, migraciones y almacenamiento",
            "keywords": ["base de datos", "modelo", "tabla", "persistencia", "almacenamiento", "migración", "sql"]
        },
        {
            "name": "Frontend y UI/UX",
            "description": "Interfaz de usuario, componentes y experiencia",
            "keywords": ["frontend", "interfaz", "componente", "ui", "ux", "formulario", "vista", "página"]
        },
        {
            "name": "Reportes y Analytics",
            "description": "Generación de reportes, análisis y exportación",
            "keywords": ["reporte", "report", "analytics", "análisis", "exportar", "csv", "pdf", "estadística"]
        },
        {
            "name": "Notificaciones y Comunicación",
            "description": "Sistema de notificaciones, emails y mensajería",
            "keywords": ["notificación", "email", "correo", "mensaje", "alerta", "push", "sms"]
        },
        {
            "name": "Configuración y Administración",
            "description": "Configuración del sistema, parametrización y settings",
            "keywords": ["configuración", "settings", "parámetro", "admin", "administración", "setup"]
        },
    ]
    
    # Inicializar módulos
    modules = []
    for template in module_templates:
        modules.append({
            "name": template["name"],
            "description": template["description"],
            "keywords": template["keywords"],
            "stories": []
        })
    
    # Módulo "catch-all" para requisitos que no encajan en ninguna categoría
    modules.append({
        "name": "Funcionalidades Generales",
        "description": f"Otras funcionalidades de {project_name}",
        "keywords": [],
        "stories": []
    })
    
    # Asignar cada requisito al módulo más relevante
    for requirement in requirements:
        req_lower = requirement.lower()
        best_match = None
        best_score = 0
        
        for module in modules[:-1]:  # Excluir el catch-all en esta primera pasada
            score = sum(1 for keyword in module["keywords"] if keyword in req_lower)
            if score > best_score:
                best_score = score
                best_match = module
        
        if best_match and best_score > 0:
            best_match["stories"].append(requirement)
        else:
            # No match: agregar al catch-all
            modules[-1]["stories"].append(requirement)
    
    # Filtrar módulos vacíos
    modules = [m for m in modules if len(m["stories"]) > 0]
    
    # Si solo quedó el catch-all, renombrarlo
    if len(modules) == 1 and modules[0]["name"] == "Funcionalidades Generales":
        modules[0]["name"] = f"Implementación de {project_name}"
        modules[0]["description"] = f"Desarrollo completo del proyecto {project_name}"
    
    return modules


def generate_subtasks_for_story(story_requirement: str) -> List[str]:
    """
    Genera subtareas técnicas para una historia de usuario.
    
    Por cada historia, genera 2-4 subtareas que representen pasos técnicos
    específicos necesarios para implementar la historia.
    
    Args:
        story_requirement: Texto de la historia/requisito
    
    Returns:
        Lista de subtareas técnicas (strings)
    
    Example:
        Input: "Sistema de login con email y contraseña"
        Output: [
            "Crear endpoint POST /auth/login",
            "Implementar validación de credenciales",
            "Generar y retornar JWT token",
            "Agregar tests unitarios de autenticación"
        ]
    """
    # Limpiar el texto
    clean_text = story_requirement.strip().lstrip("-•*123456789. ")
    
    # Keywords para determinar el tipo de tarea
    ui_keywords = ["interfaz", "formulario", "vista", "página", "pantalla", "ui", "ux", "componente"]
    api_keywords = ["api", "endpoint", "servicio", "backend", "rest"]
    db_keywords = ["base de datos", "modelo", "tabla", "persistencia", "almacenar"]
    auth_keywords = ["login", "auth", "autenticación", "registro", "contraseña", "sesión"]
    report_keywords = ["reporte", "report", "exportar", "csv", "pdf"]
    
    text_lower = clean_text.lower()
    subtasks = []
    
    # Identificar tipo de historia y generar subtareas apropiadas
    if any(kw in text_lower for kw in auth_keywords):
        # Historia de autenticación
        if "login" in text_lower:
            subtasks.extend([
                "Crear endpoint POST /auth/login",
                "Implementar validación de credenciales",
                "Generar y retornar JWT token"
            ])
        elif "registro" in text_lower:
            subtasks.extend([
                "Crear endpoint POST /auth/register",
                "Validar datos de entrada",
                "Encriptar contraseña y almacenar usuario"
            ])
        else:
            subtasks.extend([
                "Implementar lógica de autenticación",
                "Configurar middleware de seguridad",
                "Agregar tests de autenticación"
            ])
    
    elif any(kw in text_lower for kw in api_keywords):
        # Historia de API/Backend
        subtasks.extend([
            f"Diseñar endpoint REST",
            "Implementar lógica de negocio",
            "Agregar validación de entrada",
            "Documentar endpoint en OpenAPI"
        ])
    
    elif any(kw in text_lower for kw in ui_keywords):
        # Historia de UI/Frontend
        subtasks.extend([
            "Diseñar interfaz de usuario",
            "Implementar componente React/Vue",
            "Conectar con API backend",
            "Agregar validación de formularios"
        ])
    
    elif any(kw in text_lower for kw in db_keywords):
        # Historia de Base de Datos
        subtasks.extend([
            "Diseñar esquema de base de datos",
            "Crear migración de base de datos",
            "Implementar modelo ORM",
            "Agregar índices necesarios"
        ])
    
    elif any(kw in text_lower for kw in report_keywords):
        # Historia de Reportes
        subtasks.extend([
            "Diseñar formato de reporte",
            "Implementar generación de datos",
            "Agregar exportación a PDF/CSV",
            "Optimizar consultas de datos"
        ])
    
    else:
        # Historia genérica - subtareas básicas
        subtasks.extend([
            "Analizar requisitos técnicos",
            "Implementar funcionalidad principal",
            "Agregar tests unitarios",
            "Documentar código"
        ])
    
    # Limitar a 3-4 subtareas máximo
    return subtasks[:4]

