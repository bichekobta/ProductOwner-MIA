"""
Custom exceptions for the Developer Agent
"""


class DeveloperAgentException(Exception):
    """Base exception for Developer Agent"""
    def __init__(self, message: str, error_code: str = "UNKNOWN_ERROR", details: dict = None):
        self.message = message
        self.error_code = error_code
        self.details = details or {}
        super().__init__(self.message)


class QuotaExceededError(DeveloperAgentException):
    """Raised when an external service quota is exceeded"""
    def __init__(self, message: str, service: str = "codex", details: dict = None):
        super().__init__(
            message=message,
            error_code="QUOTA_EXCEEDED",
            details={"service": service, **(details or {})}
        )


class AuthenticationError(DeveloperAgentException):
    """Raised when authentication fails"""
    def __init__(self, message: str, details: dict = None):
        super().__init__(
            message=message,
            error_code="AUTH_ERROR",
            details=details or {}
        )


class ServiceUnavailableError(DeveloperAgentException):
    """Raised when a service is unavailable"""
    def __init__(self, message: str, service: str = "unknown", details: dict = None):
        super().__init__(
            message=message,
            error_code="SERVICE_UNAVAILABLE",
            details={"service": service, **(details or {})}
        )
