"""
Structured logging configuration for AI Factory.

Provides JSON-formatted logging for better observability and log aggregation.
"""

import logging
import sys
from datetime import datetime
from typing import Optional
from pythonjsonlogger import jsonlogger


class CustomJsonFormatter(jsonlogger.JsonFormatter):
    """
    Custom JSON formatter with AI Factory specific fields.
    
    Adds:
    - service: Service name
    - environment: Deployment environment
    - timestamp: ISO 8601 timestamp
    - level: Log level name
    - correlation_id: Request correlation ID (if available)
    """
    
    def add_fields(self, log_record, record, message_dict):
        """Add custom fields to log record."""
        super().add_fields(log_record, record, message_dict)
        
        # Add timestamp in ISO 8601 format
        log_record['timestamp'] = datetime.utcnow().isoformat() + 'Z'
        
        # Add log level
        log_record['level'] = record.levelname
        
        # Add logger name
        log_record['logger'] = record.name
        
        # Add service name if provided
        if hasattr(record, 'service'):
            log_record['service'] = record.service
        
        # Add environment if provided
        if hasattr(record, 'environment'):
            log_record['environment'] = record.environment
        
        # Add correlation ID if provided (from headers)
        if hasattr(record, 'correlation_id'):
            log_record['correlation_id'] = record.correlation_id
        
        # Add user ID if provided (from auth context)
        if hasattr(record, 'user_id'):
            log_record['user_id'] = record.user_id
        
        # Add request ID if provided
        if hasattr(record, 'request_id'):
            log_record['request_id'] = record.request_id


def setup_logging(
    service_name: str,
    level: str = "INFO",
    environment: str = "development"
) -> logging.Logger:
    """
    Setup structured JSON logging for a service.
    
    Args:
        service_name: Name of the service (e.g., "rest-api", "orchestrator")
        level: Log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        environment: Deployment environment (development, staging, production)
    
    Returns:
        Configured logger instance
    
    Example:
        >>> logger = setup_logging("rest-api", "INFO", "production")
        >>> logger.info("Service started", extra={"port": 8000})
        {"timestamp": "2025-10-28T01:00:00Z", "level": "INFO", "service": "rest-api", ...}
    """
    # Create handler
    handler = logging.StreamHandler(sys.stdout)
    
    # Create JSON formatter
    formatter = CustomJsonFormatter(
        '%(timestamp)s %(level)s %(service)s %(name)s %(message)s'
    )
    
    handler.setFormatter(formatter)
    
    # Get or create logger
    logger = logging.getLogger(service_name)
    logger.handlers.clear()  # Remove existing handlers
    logger.addHandler(handler)
    logger.setLevel(level.upper())
    
    # Add default context
    logger = logging.LoggerAdapter(logger, {
        'service': service_name,
        'environment': environment
    })
    
    return logger


def add_correlation_id(logger: logging.Logger, correlation_id: str) -> logging.LoggerAdapter:
    """
    Add correlation ID to logger context.
    
    Args:
        logger: Base logger
        correlation_id: Correlation ID from X-Correlation-ID header
    
    Returns:
        Logger adapter with correlation ID
    
    Example:
        >>> base_logger = setup_logging("rest-api")
        >>> request_logger = add_correlation_id(base_logger, "abc-123")
        >>> request_logger.info("Processing request")
    """
    return logging.LoggerAdapter(logger, {'correlation_id': correlation_id})


def add_user_context(
    logger: logging.Logger,
    user_id: str,
    correlation_id: Optional[str] = None
) -> logging.LoggerAdapter:
    """
    Add user context to logger.
    
    Args:
        logger: Base logger
        user_id: Authenticated user ID
        correlation_id: Optional correlation ID
    
    Returns:
        Logger adapter with user context
    
    Example:
        >>> base_logger = setup_logging("orchestrator")
        >>> user_logger = add_user_context(base_logger, "user123", "abc-123")
        >>> user_logger.info("Session created")
    """
    extra = {'user_id': user_id}
    if correlation_id:
        extra['correlation_id'] = correlation_id
    
    return logging.LoggerAdapter(logger, extra)


# Convenience function for quick setup
def get_logger(service_name: str, level: str = "INFO") -> logging.Logger:
    """
    Quick logger setup with defaults.
    
    Args:
        service_name: Service name
        level: Log level
    
    Returns:
        Configured logger
    """
    import os
    environment = os.getenv("ENVIRONMENT", "development")
    return setup_logging(service_name, level, environment)

