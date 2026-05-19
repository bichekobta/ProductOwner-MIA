"""Utility helpers to send SMTP notifications for the developer agent."""

from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage
from typing import Optional

logger = logging.getLogger(__name__)


def _load_smtp_config() -> tuple[str | None, int, str | None, str | None, str | None]:
    """Load SMTP configuration at call time to honor dynamic env updates."""
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port_raw = os.getenv("SMTP_PORT", "587")
    try:
        smtp_port = int(smtp_port_raw)
    except ValueError:
        logger.warning("Invalid SMTP_PORT value: %s; falling back to 587", smtp_port_raw)
        smtp_port = 587
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM") or smtp_user
    return smtp_host, smtp_port, smtp_user, smtp_password, smtp_from


def send_notification_email(
    to_email: str,
    subject: str,
    text_body: str,
    html_body: Optional[str] = None,
) -> bool:
    """
    Send an email using SMTP credentials provided via environment variables.

    Returns True if the email was sent successfully, False otherwise.
    """
    smtp_host, smtp_port, smtp_user, smtp_password, smtp_from = _load_smtp_config()
    if not smtp_host or not smtp_from:
        logger.warning(
            "SMTP configuration missing; skipping email notification | host=%s | from=%s",
            smtp_host,
            smtp_from,
        )
        return False
    logger.info(
        "[Email] Preparing SMTP send | host=%s | port=%s | from=%s | to=%s",
        smtp_host,
        smtp_port,
        smtp_from,
        to_email,
    )

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = smtp_from
    msg["To"] = to_email
    msg.set_content(text_body)
    if html_body:
        msg.add_alternative(html_body, subtype="html")

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            server.starttls()
            if smtp_user and smtp_password:
                server.login(smtp_user, smtp_password)
            server.send_message(msg)
        logger.info(" Notification email sent to %s | subject=%s", to_email, subject)
        return True
    except Exception as exc:
        logger.error(" Failed to send notification email to %s: %s", to_email, exc)
        return False
