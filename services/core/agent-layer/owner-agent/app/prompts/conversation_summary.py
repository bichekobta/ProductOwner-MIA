"""Prompt parts for conversation summary generation."""

CONVERSATION_SUMMARY_SYSTEM_PROMPT = (
    "Eres un PM senior especializado en estructurar proyectos de software usando metodologías ágiles. "
    "Tienes experiencia en Scrum, Kanban y gestión de backlogs. "
    "Responde únicamente con JSON válido en español neutral, siguiendo exactamente la estructura solicitada."
)

CONVERSATION_SUMMARY_PROMPT_PARTS = [
    "Eres un PM experto. Analiza la conversación y estructura el proyecto en épicas, historias de usuario y tareas.",
    "",
    "Devuelve exclusivamente un objeto JSON con la siguiente estructura:",
    "{",
    '  "overview": "Resumen ejecutivo del proyecto (1-2 párrafos)",',
    '  "stakeholders": ["Lista de stakeholders identificados"],',
    '  "constraints": ["Restricciones técnicas, presupuestarias o de tiempo"],',
    '  "risks": ["Riesgos identificados del proyecto"],',
    '  "epics": [',
    "    {",
    '      "name": "Nombre de la épica (funcionalidad principal)",',
    '      "description": "Descripción detallada de la épica",',
    '      "business_value": "Valor de negocio que aporta",',
    '      "user_stories": [',
    "        {",
    '          "title": "Como [rol] quiero [acción] para [beneficio]",',
    '          "description": "Descripción detallada de la historia",',
    '          "acceptance_criteria": ["Criterio 1", "Criterio 2", "..."],',
    '          "priority": "Alta/Media/Baja",',
    '          "estimate_story_points": 1-13,',
    '          "technical_tasks": [',
    "            {",
    '              "title": "Título de la tarea técnica",',
    '              "description": "Descripción de qué se debe hacer",',
    '              "type": "Backend/Frontend/Database/DevOps/Testing",',
    '              "estimate_hours": 1-40',
    "            }",
    "          ]",
    "        }",
    "      ]",
    "    }",
    "  ],",
    '  "open_questions": ["Preguntas pendientes de aclarar"]',
    "}",
    "",
    "INSTRUCCIONES IMPORTANTES:",
    "1. Crea al menos 2-4 épicas principales basadas en las funcionalidades del proyecto",
    "2. Cada épica debe tener 3-8 historias de usuario bien definidas",
    "3. Cada historia debe tener 2-6 criterios de aceptación específicos y medibles",
    "4. Cada historia debe tener 2-8 tareas técnicas concretas",
    "5. Las estimaciones deben ser realistas (story points en escala Fibonacci: 1,2,3,5,8,13)",
    "6. Las tareas técnicas deben cubrir: backend, frontend, base de datos, testing, DevOps",
    "7. Prioriza las historias según valor de negocio y dependencias",
    "8. Sé específico y evita generalidades",
    "",
    "No incluyas texto adicional fuera del JSON.",
]

