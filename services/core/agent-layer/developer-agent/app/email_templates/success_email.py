"""Success email template builder for project completion notifications."""

from typing import Dict, Optional


def build_success_email(
    project_name: str,
    files_count: int,
    commit_sha: str,
    repo_url: str,
    branch_name: str,
    pr_url: Optional[str] = None,
    pr_number: Optional[str] = None,
) -> Dict[str, str]:
    """Build success notification email for completed development.

    Args:
        project_name: Name of the project
        files_count: Number of files generated
        commit_sha: Git commit SHA
        repo_url: Repository URL
        branch_name: Git branch name
        pr_url: Pull request URL (optional)
        pr_number: Pull request number (optional)

    Returns:
        Dictionary with 'subject', 'text_body', and 'html_body' keys
    """
    subject = f"[IA-Factory] Código generado - {project_name}"

    # Build text version
    text_body = f"""¡Hola!

El proceso de desarrollo ha finalizado exitosamente para el proyecto "{project_name}".

Resumen:
 Archivos generados: {files_count}
 Commit: {commit_sha}
 Repositorio: {repo_url}
 Branch: {branch_name}
"""

    if pr_url:
        text_body += f"\n Pull Request: {pr_url}\n"

    text_body += f"""
Próximos pasos:
1. Revisa el código generado en el repositorio
"""
    if pr_url:
        text_body += f"2. Revisa y aprueba el Pull Request #{pr_number}\n"
        text_body += "3. Realiza las pruebas necesarias\n"
    else:
        text_body += f"2. Revisa el branch '{branch_name}'\n"
        text_body += "3. Realiza las pruebas necesarias\n"

    text_body += """
¡Gracias por usar IA-Factory!

---
Este es un correo automático generado por IA-Factory.
"""

    # Build HTML version
    html_body = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px 10px 0 0;
            text-align: center;
        }}
        .header h1 {{
            margin: 0;
            font-size: 24px;
        }}
        .content {{
            background: #f8f9fa;
            padding: 30px;
            border-radius: 0 0 10px 10px;
        }}
        .success-badge {{
            background: #10b981;
            color: white;
            padding: 8px 16px;
            border-radius: 20px;
            display: inline-block;
            margin: 10px 0;
            font-weight: 600;
        }}
        .info-box {{
            background: white;
            border-left: 4px solid #667eea;
            padding: 15px;
            margin: 15px 0;
            border-radius: 4px;
        }}
        .info-item {{
            margin: 10px 0;
            display: flex;
            align-items: center;
        }}
        .info-label {{
            font-weight: 600;
            min-width: 140px;
            color: #555;
        }}
        .info-value {{
            color: #333;
        }}
        .cta-button {{
            display: inline-block;
            background: #667eea;
            color: white;
            padding: 12px 30px;
            text-decoration: none;
            border-radius: 6px;
            margin: 20px 0;
            font-weight: 600;
        }}
        .cta-button:hover {{
            background: #5568d3;
        }}
        .steps {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            margin: 20px 0;
        }}
        .step {{
            margin: 15px 0;
            padding-left: 30px;
            position: relative;
        }}
        .step:before {{
            content: "→";
            position: absolute;
            left: 0;
            color: #667eea;
            font-weight: bold;
        }}
        .footer {{
            text-align: center;
            margin-top: 30px;
            padding-top: 20px;
            border-top: 1px solid #ddd;
            color: #666;
            font-size: 12px;
        }}
        .code {{
            background: #f1f3f4;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: 'Courier New', monospace;
            font-size: 13px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1> Código Generado Exitosamente</h1>
        <p style="margin: 10px 0 0 0; opacity: 0.9;">{project_name}</p>
    </div>

    <div class="content">
        <div class="success-badge"> Desarrollo Completado</div>

        <p>¡Hola!</p>

        <p>El proceso de desarrollo ha finalizado exitosamente. Tu código ha sido generado y subido al repositorio.</p>

        <div class="info-box">
            <div class="info-item">
                <span class="info-label"> Archivos generados:</span>
                <span class="info-value"><strong>{files_count}</strong></span>
            </div>
            <div class="info-item">
                <span class="info-label"> Commit:</span>
                <span class="info-value"><span class="code">{commit_sha}</span></span>
            </div>
            <div class="info-item">
                <span class="info-label"> Branch:</span>
                <span class="info-value"><span class="code">{branch_name}</span></span>
            </div>
"""

    if pr_url:
        html_body += f"""
            <div class="info-item">
                <span class="info-label"> Pull Request:</span>
                <span class="info-value"><a href="{pr_url}">#{pr_number}</a></span>
            </div>
"""

    html_body += """
        </div>
"""

    if repo_url:
        html_body += f"""
        <div style="text-align: center;">
            <a href="{repo_url}" class="cta-button">Ver Repositorio en GitHub</a>
        </div>
"""

    if pr_url:
        html_body += f"""
        <div style="text-align: center; margin-top: 10px;">
            <a href="{pr_url}" class="cta-button" style="background: #10b981;">Revisar Pull Request</a>
        </div>
"""

    html_body += """
        <div class="steps">
            <h3 style="margin-top: 0; color: #333;"> Próximos Pasos</h3>
"""

    if pr_url:
        html_body += f"""
            <div class="step">Revisa el código generado en el repositorio</div>
            <div class="step">Revisa y aprueba el Pull Request #{pr_number}</div>
            <div class="step">Realiza las pruebas necesarias antes de hacer merge</div>
"""
    else:
        html_body += f"""
            <div class="step">Revisa el código generado en el repositorio</div>
            <div class="step">Revisa el branch <span class="code">{branch_name}</span></div>
            <div class="step">Realiza las pruebas necesarias</div>
"""

    html_body += """
        </div>

        <p style="margin-top: 30px;">¡Gracias por usar IA-Factory! </p>
    </div>

    <div class="footer">
        <p>Este es un correo automático generado por IA-Factory.<br>
        No respondas a este mensaje.</p>
    </div>
</body>
</html>
"""

    return {
        "subject": subject,
        "text_body": text_body,
        "html_body": html_body,
    }
