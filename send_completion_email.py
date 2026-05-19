#!/usr/bin/env python3
"""
Script to send completion email for Developer Agent finalization.
"""

import argparse
import logging
import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def send_completion_email(
    to_email: str,
    project_name: str,
    github_url: str,
    smtp_host: str,
    smtp_port: int,
    smtp_user: str,
    smtp_password: str,
    smtp_from: str,
):
    """Send completion email."""

    subject = f"✅ Proyecto Finalizado: {project_name}"

    html_body = f"""
    <html>
      <head>
        <style>
          body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
          .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
          .header {{ background-color: #4CAF50; color: white; padding: 20px; text-align: center; border-radius: 5px 5px 0 0; }}
          .content {{ background-color: #f9f9f9; padding: 20px; border-radius: 0 0 5px 5px; }}
          .button {{ display: inline-block; padding: 10px 20px; background-color: #4CAF50; color: white; text-decoration: none; border-radius: 5px; margin: 10px 0; }}
          .footer {{ text-align: center; margin-top: 20px; font-size: 12px; color: #666; }}
        </style>
      </head>
      <body>
        <div class="container">
          <div class="header">
            <h1>✅ Proyecto Finalizado</h1>
          </div>
          <div class="content">
            <h2>{project_name}</h2>
            <p>El Developer Agent ha finalizado exitosamente la generación de código para tu proyecto.</p>

            <h3>📦 Entregables:</h3>
            <ul>
              <li>✅ Código fuente generado</li>
              <li>✅ Documentación del proyecto</li>
              <li>✅ Subido a GitHub</li>
              <li>✅ Artifacts almacenados en MinIO</li>
            </ul>

            <h3>🔗 Acceso al Código:</h3>
            <p>Tu código está disponible en GitHub:</p>
            <p style="text-align: center;">
              <a href="{github_url}" class="button">Ver Repositorio en GitHub</a>
            </p>
            <p style="background-color: #e8e8e8; padding: 10px; border-radius: 3px; font-family: monospace; word-break: break-all;">
              {github_url}
            </p>

            <h3>📄 Documentación Incluida:</h3>
            <ul>
              <li><strong>README.md</strong>: Visión general del proyecto</li>
              <li><strong>docs/PROJECT_OVERVIEW.md</strong>: Descripción detallada</li>
              <li><strong>docs/CODE_REFERENCE.md</strong>: Referencia del código</li>
              <li><strong>docs/API_DOCUMENTATION.md</strong>: Documentación de la API</li>
              <li><strong>docs/DEVELOPMENT_PLAN.md</strong>: Plan de desarrollo</li>
            </ul>

            <h3>🚀 Próximos Pasos:</h3>
            <ol>
              <li>Revisa el código en GitHub</li>
              <li>Lee la documentación en el directorio <code>/docs</code></li>
              <li>Clona el repositorio localmente</li>
              <li>Sigue las instrucciones del README para configurar el proyecto</li>
            </ol>

            <p>Si tienes alguna pregunta o necesitas modificaciones, no dudes en contactarnos.</p>
          </div>
          <div class="footer">
            <p>Generado por <strong>AI Factory Developer Agent</strong></p>
            <p>Este es un correo automático. Por favor no respondas a este mensaje.</p>
          </div>
        </div>
      </body>
    </html>
    """

    text_body = f"""
    ✅ PROYECTO FINALIZADO: {project_name}

    El Developer Agent ha finalizado exitosamente la generación de código para tu proyecto.

    📦 ENTREGABLES:
    - ✅ Código fuente generado
    - ✅ Documentación del proyecto
    - ✅ Subido a GitHub
    - ✅ Artifacts almacenados en MinIO

    🔗 ACCESO AL CÓDIGO:
    Tu código está disponible en GitHub:
    {github_url}

    📄 DOCUMENTACIÓN INCLUIDA:
    - README.md: Visión general del proyecto
    - docs/PROJECT_OVERVIEW.md: Descripción detallada
    - docs/CODE_REFERENCE.md: Referencia del código
    - docs/API_DOCUMENTATION.md: Documentación de la API
    - docs/DEVELOPMENT_PLAN.md: Plan de desarrollo

    🚀 PRÓXIMOS PASOS:
    1. Revisa el código en GitHub
    2. Lee la documentación en el directorio /docs
    3. Clona el repositorio localmente
    4. Sigue las instrucciones del README para configurar el proyecto

    Si tienes alguna pregunta o necesitas modificaciones, no dudes en contactarnos.

    ---
    Generado por AI Factory Developer Agent
    Este es un correo automático. Por favor no respondas a este mensaje.
    """

    # Create message
    msg = MIMEMultipart('alternative')
    msg['Subject'] = subject
    msg['From'] = smtp_from
    msg['To'] = to_email

    # Attach parts
    part1 = MIMEText(text_body, 'plain', 'utf-8')
    part2 = MIMEText(html_body, 'html', 'utf-8')
    msg.attach(part1)
    msg.attach(part2)

    # Send email
    logger.info(f"Sending completion email to {to_email}")
    logger.info(f"SMTP: {smtp_host}:{smtp_port} (user: {smtp_user})")

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            server.login(smtp_user, smtp_password)
            server.send_message(msg)

        logger.info("✅ Email sent successfully")
        return True

    except Exception as e:
        logger.error(f"❌ Failed to send email: {e}", exc_info=True)
        return False


def main():
    parser = argparse.ArgumentParser(description="Send completion email")
    parser.add_argument("--to", required=True, help="Recipient email")
    parser.add_argument("--project-name", required=True, help="Project name")
    parser.add_argument("--github-url", required=True, help="GitHub repository URL")
    parser.add_argument("--smtp-host", default=os.getenv("SMTP_HOST", "smtp.gmail.com"), help="SMTP host")
    parser.add_argument("--smtp-port", type=int, default=int(os.getenv("SMTP_PORT", "587")), help="SMTP port")
    parser.add_argument("--smtp-user", default=os.getenv("SMTP_USER", ""), help="SMTP user")
    parser.add_argument("--smtp-password", default=os.getenv("SMTP_PASSWORD", ""), help="SMTP password")
    parser.add_argument("--smtp-from", default=os.getenv("SMTP_FROM", ""), help="From email")

    args = parser.parse_args()

    if not args.smtp_user or not args.smtp_password:
        logger.error("SMTP credentials not provided")
        return 1

    success = send_completion_email(
        to_email=args.to,
        project_name=args.project_name,
        github_url=args.github_url,
        smtp_host=args.smtp_host,
        smtp_port=args.smtp_port,
        smtp_user=args.smtp_user,
        smtp_password=args.smtp_password,
        smtp_from=args.smtp_from,
    )

    return 0 if success else 1


if __name__ == "__main__":
    exit(main())
