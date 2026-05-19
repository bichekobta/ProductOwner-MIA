"""Email templates module for developer agent.

Contains all email template builders for notifications.
"""

from .success_email import build_success_email
from .start_email import build_start_email

__all__ = [
    "build_success_email",
    "build_start_email",
]
