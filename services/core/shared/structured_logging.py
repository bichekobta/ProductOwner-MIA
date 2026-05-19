"""Structured Logging Module - Fase 2: Observabilidad.

Provides JSON-formatted logging with secret redaction for production readiness.
"""

import logging
import json
import re
from typing import Any, Dict
from datetime import datetime


# ============================================
# SECRET PATTERNS (Fase 2)
# ============================================
# Regex patterns to detect and redact secrets in logs

SECRET_PATTERNS = [
    # GitHub tokens (any length after prefix)
    (re.compile(r'ghp_[a-zA-Z0-9]{20,}'), '[REDACTED_GITHUB_TOKEN]'),
    (re.compile(r'github_pat_[a-zA-Z0-9_]{50,}'), '[REDACTED_GITHUB_PAT]'),
    
    # Atlassian tokens (any length after prefix)
    (re.compile(r'ATATT[a-zA-Z0-9_-]{10,}'), '[REDACTED_ATLASSIAN_TOKEN]'),
    (re.compile(r'ATCTT[a-zA-Z0-9_-]{10,}'), '[REDACTED_ATLASSIAN_API_TOKEN]'),
    
    # Bearer tokens
    (re.compile(r'Bearer [a-zA-Z0-9._-]{20,}'), 'Bearer [REDACTED]'),
    
    # Generic API keys
    (re.compile(r'["\']?api[_-]?key["\']?\s*[:=]\s*["\']?[a-zA-Z0-9]{20,}["\']?', re.IGNORECASE), 
     '"api_key": "[REDACTED]"'),
    
    # Passwords in JSON
    (re.compile(r'"password"\s*:\s*"[^"]+"'), '"password": "[REDACTED]"'),
    (re.compile(r'"token"\s*:\s*"[^"]+"'), '"token": "[REDACTED]"'),
    
    # AWS keys
    (re.compile(r'AKIA[0-9A-Z]{16}'), '[REDACTED_AWS_KEY]'),
    
    # Generic secrets (conservative pattern)
    (re.compile(r'["\']?secret["\']?\s*[:=]\s*["\']?[a-zA-Z0-9+/=]{20,}["\']?', re.IGNORECASE),
     '"secret": "[REDACTED]"'),
]


def redact_secrets(message: str) -> str:
    """Redact secrets from a log message.
    
    Args:
        message: Log message that may contain secrets
        
    Returns:
        Message with secrets redacted
    """
    for pattern, replacement in SECRET_PATTERNS:
        message = pattern.sub(replacement, message)
    return message


# ============================================
# JSON FORMATTER (Fase 2)
# ============================================

class JSONFormatter(logging.Formatter):
    """Format log records as JSON with secret redaction."""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON.
        
        Args:
            record: Log record to format
            
        Returns:
            JSON-formatted log entry
        """
        # Build base log entry
        log_data: Dict[str, Any] = {
            "timestamp": datetime.now(datetime.UTC if hasattr(datetime, 'UTC') else None).isoformat() if hasattr(datetime, 'UTC') else datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": redact_secrets(record.getMessage()),
            "module": record.module,
            "function": record.funcName,
            "line": record.lineno,
        }
        
        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = redact_secrets(self.formatException(record.exc_info))
        
        # Add custom fields from extra
        if hasattr(record, "correlation_id"):
            log_data["correlation_id"] = record.correlation_id
        if hasattr(record, "tool"):
            log_data["tool"] = record.tool
        if hasattr(record, "plugin"):
            log_data["plugin"] = record.plugin
        if hasattr(record, "user_id"):
            log_data["user_id"] = record.user_id
        if hasattr(record, "duration_ms"):
            log_data["duration_ms"] = record.duration_ms
        if hasattr(record, "status"):
            log_data["status"] = record.status
        
        return json.dumps(log_data)


# ============================================
# STRUCTURED LOGGER SETUP (Fase 2)
# ============================================

def setup_structured_logging(
    name: str,
    level: str = "INFO",
    enable_json: bool = True
) -> logging.Logger:
    """Setup structured logger with JSON formatting and secret redaction.
    
    Args:
        name: Logger name (usually __name__)
        level: Log level (DEBUG, INFO, WARNING, ERROR)
        enable_json: Enable JSON formatting (default: True)
        
    Returns:
        Configured logger
        
    Example:
        >>> logger = setup_structured_logging("mcp-server", "INFO")
        >>> logger.info("Tool called", extra={
        ...     "tool": "jira_create_issue",
        ...     "correlation_id": "abc-123",
        ...     "duration_ms": 250
        ... })
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    
    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Create console handler
    handler = logging.StreamHandler()
    
    # Set formatter based on enable_json flag
    if enable_json:
        formatter = JSONFormatter()
    else:
        # Fallback to standard format for development
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
    
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    
    # Don't propagate to root logger
    logger.propagate = False
    
    return logger


# ============================================
# HELPER FUNCTIONS (Fase 2)
# ============================================

def log_tool_call(
    logger: logging.Logger,
    tool_name: str,
    duration_ms: float,
    status: str = "success",
    correlation_id: str = None,
    user_id: str = None,
    plugin: str = None
) -> None:
    """Log a tool call with structured data.
    
    Args:
        logger: Logger instance
        tool_name: Name of the tool called
        duration_ms: Duration in milliseconds
        status: "success" or "error"
        correlation_id: Optional correlation ID for tracing
        user_id: Optional user ID
        plugin: Optional plugin name
        
    Example:
        >>> log_tool_call(
        ...     logger,
        ...     "jira_create_issue",
        ...     250.5,
        ...     status="success",
        ...     correlation_id="abc-123"
        ... )
    """
    extra = {
        "tool": tool_name,
        "duration_ms": duration_ms,
        "status": status,
    }
    
    if correlation_id:
        extra["correlation_id"] = correlation_id
    if user_id:
        extra["user_id"] = user_id
    if plugin:
        extra["plugin"] = plugin
    
    level = logging.INFO if status == "success" else logging.ERROR
    logger.log(
        level,
        f"Tool call: {tool_name} - {status}",
        extra=extra
    )


def log_error(
    logger: logging.Logger,
    error: Exception,
    context: Dict[str, Any] = None
) -> None:
    """Log an error with context.
    
    Args:
        logger: Logger instance
        error: Exception that occurred
        context: Optional context dictionary
        
    Example:
        >>> try:
        ...     # some operation
        ...     pass
        ... except Exception as e:
        ...     log_error(logger, e, {"tool": "jira_create_issue"})
    """
    extra = context or {}
    logger.error(
        f"{type(error).__name__}: {str(error)}",
        extra=extra,
        exc_info=True
    )


# ============================================
# TESTING FUNCTION (Fase 2)
# ============================================

def test_secret_redaction():
    """Test secret redaction patterns.
    
    Returns:
        bool: True if all tests pass
    """
    test_cases = [
        ("My token is ghp_1234567890123456789012345678901234", "[REDACTED_GITHUB_TOKEN]"),
        ("Bearer eyJhbGciOiJIUzI1NiIsInR5cCI", "Bearer [REDACTED]"),
        ('{"password": "secret123"}', '"password": "[REDACTED]"'),
        ("ATATT3xFfGN0bG9z1234567890", "[REDACTED_ATLASSIAN_TOKEN]"),
        ("No secrets here", "No secrets here"),
    ]
    
    all_passed = True
    for test_input, expected_pattern in test_cases:
        result = redact_secrets(test_input)
        if expected_pattern not in result and test_input != expected_pattern:
            print(f"❌ FAIL: {test_input[:50]}... → {result}")
            all_passed = False
        else:
            print(f"✅ PASS: Secret redacted correctly")
    
    return all_passed


if __name__ == "__main__":
    # Test secret redaction
    print("Testing secret redaction...")
    test_secret_redaction()
    
    # Demo structured logging
    print("\nDemo structured logging:")
    logger = setup_structured_logging("test-logger", "INFO", enable_json=True)
    
    logger.info("Tool called successfully", extra={
        "tool": "jira_create_issue",
        "correlation_id": "abc-123",
        "duration_ms": 250,
        "status": "success"
    })
    
    logger.warning("Large payload detected", extra={
        "tool": "github_search_code",
        "payload_size": 5000000
    })
    
    try:
        raise ValueError("Simulated error")
    except Exception as e:
        log_error(logger, e, {"tool": "test_tool"})

