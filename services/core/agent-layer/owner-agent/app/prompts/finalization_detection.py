"""Prompt template for detecting if user wants to finalize conversation."""

FINALIZATION_DETECTION_PROMPT_TEMPLATE = """Analiza el mensaje del usuario y determina si quiere finalizar la conversación con el PM y crear el backlog en Jira.

MENSAJE DEL USUARIO:
"{user_message}"

CONTEXTO:
- El usuario ha estado conversando con un PM para definir un proyecto
- Se han creado {epics_count} épicas hasta el momento
- El PM ha estructurado el proyecto completo con historias y tareas

INSTRUCCIONES:
Responde ÚNICAMENTE con "SI" o "NO".

Responde "SI" si el usuario:
- Expresa satisfacción con el trabajo realizado y quiere finalizarlo
- Solicita explícitamente crear el backlog en Jira
- Indica que está listo para pasar al siguiente paso/agente
- Dice que no tiene más información que agregar
- Confirma que el proyecto está completo o listo

Responde "NO" si el usuario:
- Está preguntando algo sobre el proyecto
- Quiere agregar, modificar o clarificar información
- Está continuando la conversación normalmente
- Solo está dando una confirmación parcial (ej: "sí" a una pregunta específica del PM)

RESPUESTA (solo "SI" o "NO"):"""

