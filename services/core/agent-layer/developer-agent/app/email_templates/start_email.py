"""Start email template builder for development initiation notifications."""

from typing import Dict, List


def build_start_email(
    project_name: str,
    plan_items: List[Dict],
    time_estimate: str,
) -> Dict[str, str]:
    """Build start notification email for development initiation.

    Args:
        project_name: Name of the project
        plan_items: List of development plan items
        time_estimate: Estimated time for completion

    Returns:
        Dictionary with 'subject', 'text_body', and 'html_body' keys
    """
    subject = f"[IA-Factory] Inicio de desarrollo - {project_name}"

    # Build items list for text version
    items_text = ""
    for i, item in enumerate(plan_items[:5], 1):
        title = item.get("title", "Sin título")
        items_text += f"{i}. {title}\n"

    if len(plan_items) > 5:
        items_text += f"... y {len(plan_items) - 5} items más\n"

    # Build text version
    text_body = f"""¡Hola!

Iniciamos la fase de desarrollo para "{project_name}".

RESUMEN DEL PLAN:
• Total de items: {len(plan_items)}
• Tiempo estimado: {time_estimate}

ITEMS A IMPLEMENTAR:
{items_text}

El proceso incluye las siguientes fases:
1. Recopilación de contexto - Completado
2. Planificación (composer) - Completado
3. Implementación iterativa - En progreso...
4. Validación y empaquetado
5. Entrega final

Te enviaremos otro correo cuando el código esté listo con el enlace al repositorio.

Saludos,
IA-Factory Development Team
"""

    # Build items list for HTML version
    items_html = ""
    for i, item in enumerate(plan_items[:5], 1):
        title = item.get("title", "Sin título")
        desc = item.get("description", "")
        if desc:
            items_html += f"<li><strong>{title}</strong> - {desc}</li>"
        else:
            items_html += f"<li><strong>{title}</strong></li>"

    if len(plan_items) > 5:
        items_html += f"<li><em>... y {len(plan_items) - 5} items más</em></li>"

    # Build HTML version
    html_body = f"""
<html>
<head>
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .header {{ background-color: #4a5568; color: white; padding: 20px; text-align: center; }}
        .content {{ padding: 20px; }}
        .summary-box {{ background-color: #f7fafc; border-left: 4px solid #4299e1; padding: 15px; margin: 20px 0; }}
        .items-list {{ background-color: #fff; border: 1px solid #e2e8f0; padding: 15px; margin: 15px 0; }}
        .footer {{ background-color: #f7fafc; padding: 15px; text-align: center; font-size: 12px; color: #718096; }}
        .badge {{ display: inline-block; background-color: #48bb78; color: white; padding: 4px 12px; border-radius: 12px; font-size: 12px; }}
    </style>
</head>
<body>
    <div class="header">
        <h2> Inicio de Desarrollo</h2>
        <p>{project_name}</p>
    </div>
    <div class="content">
        <p>¡Hola!</p>
        <p>Iniciamos la fase de desarrollo para <strong>{project_name}</strong>.</p>

        <div class="summary-box">
            <h3> Resumen del Plan</h3>
            <p><strong>Total de items:</strong> {len(plan_items)}</p>
            <p><strong>Tiempo estimado:</strong> {time_estimate}</p>
        </div>

        <div class="items-list">
            <h3> Items a Implementar</h3>
            <ol>
                {items_html}
            </ol>
        </div>

        <h3> Fases del Proceso</h3>
        <ul>
            <li> Recopilación de contexto - <span class="badge">Completado</span></li>
            <li> Planificación (composer) - <span class="badge">Completado</span></li>
            <li> Implementación iterativa - <strong>En progreso...</strong></li>
            <li> Validación y empaquetado</li>
            <li> Entrega final</li>
        </ul>

        <p><strong>Te enviaremos otro correo cuando el código esté listo con el enlace al repositorio.</strong></p>
    </div>
    <div class="footer">
        <p>IA-Factory Development Team</p>
    </div>
</body>
</html>
"""

    return {
        "subject": subject,
        "text_body": text_body,
        "html_body": html_body,
    }
