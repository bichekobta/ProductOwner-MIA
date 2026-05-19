"""Diagram generation service for Owner Agent functional diagrams."""

import base64
import logging
from typing import Any, Dict, Optional

from ..config import DEFAULT_CONVERSATION_MODEL
from ..schemas import ConversationState
from .json_parsing import extract_json_block
from .llm_client import call_llm_chat

logger = logging.getLogger(__name__)


async def _embed_diagram_as_png(mermaid_code: str, diagram_name: str) -> str:
    """
    Convierte un diagrama Mermaid a PNG y lo embebe como imagen base64 en Markdown.

    Args:
        mermaid_code: Código Mermaid del diagrama
        diagram_name: Nombre descriptivo del diagrama

    Returns:
        Markdown con imagen embebida o código Mermaid como fallback
    """
    if not mermaid_code or not mermaid_code.strip():
        return f"*{diagram_name}: No disponible*"

    try:
        # Intentar importar el renderer desde múltiples rutas posibles
        render_mermaid_to_png = None
        try:
            # Ruta 1: /app/shared/diagram-renderer
            import sys
            if '/app/shared' not in sys.path:
                sys.path.insert(0, '/app/shared')
            from diagram_renderer.mermaid import render_mermaid_to_png
        except ImportError:
            try:
                # Ruta 2: shared.diagram_renderer
                from shared.diagram_renderer.diagram_renderer.mermaid import render_mermaid_to_png
            except ImportError:
                try:
                    # Ruta 3: diagram_renderer directo
                    from diagram_renderer.mermaid import render_mermaid_to_png
                except ImportError:
                    logger.warning(f"⚠️ Diagram renderer not available, using Mermaid code block for {diagram_name}")
                    return f"```mermaid\n{mermaid_code}\n```"

        if render_mermaid_to_png:
            # Renderizar a PNG
            png_bytes = await render_mermaid_to_png(mermaid_code, timeout=15.0)

            if png_bytes:
                # Convertir PNG a base64
                png_base64 = base64.b64encode(png_bytes).decode('utf-8')
                # Retornar imagen embebida en Markdown
                return f"![{diagram_name}](data:image/png;base64,{png_base64})"
            else:
                # Fallback a código Mermaid si el renderizado falla
                logger.warning(f"⚠️ Failed to render {diagram_name} to PNG, using Mermaid code block")
                return f"```mermaid\n{mermaid_code}\n```"
        else:
            return f"```mermaid\n{mermaid_code}\n```"
    except Exception as exc:
        logger.error(
            f"❌ Error embedding {diagram_name} as PNG: {exc} | Using Mermaid code block as fallback",
            exc_info=True
        )
        # Fallback a código Mermaid en caso de error
        return f"```mermaid\n{mermaid_code}\n```"


def _sanitize_mermaid_diagram(diagram_code: str) -> str:
    """
    Sanitiza código Mermaid para corregir problemas comunes de sintaxis.

    Args:
        diagram_code: Código Mermaid sin procesar

    Returns:
        Código Mermaid sanitizado
    """
    if not diagram_code:
        return diagram_code

    # Reemplazar flechas Unicode por ASCII
    diagram_code = diagram_code.replace("→", "-->")
    diagram_code = diagram_code.replace("←", "<--")
    diagram_code = diagram_code.replace("⇒", "==>")
    diagram_code = diagram_code.replace("⇐", "<==")
    
    # Eliminar guiones largos en los labels que causan problemas de parsing
    # Reemplazar secuencias de guiones largos (---...) por espacios
    import re
    # Buscar texto entre corchetes que contenga muchos guiones
    def fix_dashes_in_brackets(match):
        text = match.group(1)
        # Si tiene muchos guiones seguidos, reducirlos
        text = re.sub(r'-{3,}', ' - ', text)
        return f'["{text}"]'
    
    diagram_code = re.sub(r'\[([^\]]*-{3,}[^\]]*)\]', fix_dashes_in_brackets, diagram_code)
    
    # Eliminar caracteres especiales problemáticos en labels
    # Asegurar que textos con caracteres especiales estén entre comillas
    def ensure_quoted_special_chars(match):
        bracket_content = match.group(1)
        # Si contiene paréntesis, comas, puntos y comas, etc. y no está entre comillas
        if any(char in bracket_content for char in ['(', ')', ',', ';', ':', '?', '!', '^']):
            if not (bracket_content.startswith('"') and bracket_content.endswith('"')):
                # Limpiar comillas internas primero
                bracket_content = bracket_content.replace('"', "'")
                return f'["{bracket_content}"]'
        return f'[{bracket_content}]'
    
    diagram_code = re.sub(r'\[([^\]]+)\]', ensure_quoted_special_chars, diagram_code)
    
    # Limpiar espacios múltiples
    diagram_code = re.sub(r'  +', ' ', diagram_code)

    return diagram_code


async def generate_functional_diagram(
    state: ConversationState,
    project_context: Dict[str, Any] | None,
) -> Optional[str]:
    """
    Genera un diagrama funcional del proyecto basado en el contexto de negocio.

    El diagrama muestra el flujo funcional del sistema desde la perspectiva del usuario,
    incluyendo actores, procesos principales y sus interacciones.

    Args:
        state: Estado de la conversación del Owner Agent
        project_context: Contexto del proyecto

    Returns:
        Código Mermaid del diagrama funcional o None si falla
    """
    project_name = (
        project_context.get("project_name", "Proyecto")
        if project_context
        else "Proyecto"
    )

    logger.info(
        "[OwnerAgent] Generating functional diagram | session=%s | project=%s",
        state.session_id,
        project_name,
    )

    # Construir contexto para el diagrama
    context_parts = [
        f"Proyecto: {project_name}",
        f"Objetivo de Negocio: {state.business_objective or 'No especificado'}",
        f"Usuarios Objetivo: {state.target_users or 'No especificado'}",
        f"Resumen: {state.overview or 'No especificado'}",
    ]

    # Añadir épicas si existen
    epics = getattr(state, "epics", [])
    if epics and isinstance(epics, list) and len(epics) > 0:
        epics_summary = []
        for epic in epics[:5]:  # Máximo 5 épicas para no saturar
            if isinstance(epic, dict):
                epic_title = epic.get("title", "")
                if epic_title:
                    epics_summary.append(f"- {epic_title}")
        if epics_summary:
            context_parts.append("Épicas principales:\n" + "\n".join(epics_summary))

    context_summary = "\n".join(part for part in context_parts if part and not part.endswith(": "))

    # Construir prompt para generar el diagrama
    diagram_prompt = f"""
Eres un experto en análisis funcional de sistemas. Basándote en el siguiente contexto de negocio,
genera un diagrama funcional que muestre el flujo principal del sistema desde la perspectiva del usuario.

CONTEXTO DEL PROYECTO:
{context_summary}

GENERA un diagrama de flujo funcional en formato Mermaid (flowchart TD) que incluya:

1. **Actores principales** (usuarios, sistemas externos)
2. **Procesos clave** del sistema
3. **Flujo lógico** de las operaciones principales
4. **Puntos de decisión** si son relevantes

REGLAS CRÍTICAS DE SINTAXIS (OBLIGATORIAS):
1. Usa ÚNICAMENTE formato: flowchart TD
2. Identificadores de nodos: SOLO letras simples (A, B, C, D, etc.)
3. Flechas: SOLO usa -->, <--, ==>, <== (NUNCA flechas unicode)
4. Labels de conexiones: SOLO usa |Texto| (NUNCA guiones largos -----)
5. Textos en nodos:
   - Si contienen paréntesis u otros caracteres especiales: SIEMPRE usar comillas dobles
   - Ejemplo correcto: A["Texto con parentesis"]
   - NUNCA uses secuencias largas de guiones (---) en textos
6. Máximo 10-12 nodos para claridad
7. Cada línea debe tener formato simple: NODO --> OTRO_NODO

EJEMPLOS DE FORMATO VÁLIDO:
flowchart TD
    A[Usuario] --> B["Ingresa al Sistema"]
    B --> C["Valida Credenciales"]
    C -->|Si| D[Dashboard]
    C -->|No| E[Login]
    E --> B
    D --> F["Realiza Accion"]

EJEMPLOS DE FORMATO INCORRECTO (NO HACER):
- A -----> B (muchos guiones)
- A -> B con flechas unicode
- A[Texto (sin comillas)] (paréntesis sin comillas)
- Nodo1 --> Nodo2 (espacios en identificadores)

RESPONDE ÚNICAMENTE con un objeto JSON válido con esta estructura:
{{"functional_diagram": "flowchart TD\\n    A[Usuario] --> B[Sistema]\\n    ..."}}

NO incluyas texto antes o después del JSON. NO uses markdown code blocks.
El JSON debe ser parseable directamente.
"""

    try:
        messages = [
            {
                "role": "system",
                "content": (
                    "Eres un experto en análisis de sistemas y diagramación funcional. "
                    "Generas diagramas Mermaid precisos basados en contexto de negocio. "
                    "CRÍTICO: Responde ÚNICAMENTE con JSON válido, sin texto adicional."
                ),
            },
            {"role": "user", "content": diagram_prompt},
        ]

        reply = await call_llm_chat(
            messages,
            model=DEFAULT_CONVERSATION_MODEL,  # Usa el mismo modelo que el resto del Owner Agent
            temperature=0.2,
            max_tokens=2000,
        )

        diagram_json = extract_json_block(reply)

        if not diagram_json or "functional_diagram" not in diagram_json:
            logger.warning(
                "⚠️ LLM did not return functional_diagram field | session=%s",
                state.session_id,
            )
            # Diagrama por defecto simple
            return "flowchart TD\n    A[Usuario] --> B[Sistema]\n    B --> C[Resultado]"

        mermaid_code = diagram_json.get("functional_diagram", "")

        # Sanitizar el código Mermaid
        mermaid_code = _sanitize_mermaid_diagram(mermaid_code)

        logger.info(
            "[OwnerAgent] ✅ Functional diagram generated successfully | session=%s | length=%d",
            state.session_id,
            len(mermaid_code),
        )

        return mermaid_code

    except Exception as exc:
        logger.error(
            "❌ Failed to generate functional diagram | session=%s | error=%s",
            state.session_id,
            exc,
            exc_info=True,
        )
        # Retornar diagrama básico como fallback
        return "flowchart TD\n    A[Usuario] --> B[Sistema]\n    B --> C[Resultado]"


async def embed_functional_diagram_in_markdown(
    state: ConversationState,
    project_context: Dict[str, Any] | None,
) -> str:
    """
    Genera el diagrama funcional y lo convierte a PNG embebido en Markdown.

    Args:
        state: Estado de la conversación
        project_context: Contexto del proyecto

    Returns:
        Markdown con el diagrama embebido (PNG base64 o código Mermaid)
    """
    # Generar el diagrama Mermaid
    mermaid_code = await generate_functional_diagram(state, project_context)

    if not mermaid_code:
        return "*Diagrama Funcional: No disponible*"

    # Convertir a PNG y embeber
    embedded_diagram = await _embed_diagram_as_png(
        mermaid_code,
        "Diagrama Funcional del Proyecto"
    )

    return embedded_diagram
