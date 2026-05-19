"""Input Validators - Fase 4: Seguridad y Validación.

Validadores Pydantic para argumentos de herramientas MCP.
Protegen contra inyecciones, payloads excesivos, y datos malformados.
"""

from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Any, Dict, Optional, List
import re


# ============================================
# CONFIGURACIÓN DE SEGURIDAD (Fase 4)
# ============================================

MAX_STRING_LENGTH = 32768  # 32KB por string
MAX_ARRAY_LENGTH = 1000    # Max 1000 elementos en arrays
MAX_OBJECT_KEYS = 100      # Max 100 keys en objetos


# ============================================
# VALIDADOR BASE (Fase 4.1)
# ============================================

class ToolArgumentValidator(BaseModel):
    """Validador base para argumentos de herramientas.
    
    Configuración de seguridad común:
    - Max string length: 32KB
    - Rechaza campos no definidos
    - Valida tipos estrictamente
    """
    
    model_config = ConfigDict(
        extra="forbid",  # Rechazar campos no definidos
        str_max_length=MAX_STRING_LENGTH,
        arbitrary_types_allowed=False
    )
    
    @staticmethod
    def sanitize_html(value: str) -> str:
        """Elimina tags HTML peligrosos."""
        if not value:
            return value
        
        dangerous_patterns = [
            r'<script[^>]*>.*?</script>',
            r'<iframe[^>]*>.*?</iframe>',
            r'javascript:',
            r'on\w+\s*=',  # onclick, onload, etc.
        ]
        
        for pattern in dangerous_patterns:
            value = re.sub(pattern, '', value, flags=re.IGNORECASE | re.DOTALL)
        
        return value
    
    @staticmethod
    def validate_no_sql_injection(value: str) -> str:
        """Detecta patrones de SQL injection."""
        if not value:
            return value
        
        sql_patterns = [
            r"('\s*(or|and)\s*'?\d)",
            r"(union\s+select)",
            r"(drop\s+table)",
            r"(insert\s+into)",
            r"(delete\s+from)",
            r"(--\s*$)",
            r"(/\*.*?\*/)",
        ]
        
        for pattern in sql_patterns:
            if re.search(pattern, value, re.IGNORECASE):
                raise ValueError(f"Potentially dangerous SQL pattern detected")
        
        return value


# ============================================
# VALIDADORES JIRA (Fase 4.1)
# ============================================

class JiraCreateIssueValidator(ToolArgumentValidator):
    """Validador para jira_create_issue."""
    
    project_key: str = Field(..., min_length=1, max_length=10, pattern="^[A-Z0-9_-]+$")
    summary: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = Field(None, max_length=32768)
    issue_type: str = Field(..., pattern="^(Task|Bug|Story|Epic|Subtask)$")
    priority: Optional[str] = Field(None, pattern="^(Highest|High|Medium|Low|Lowest)$")
    assignee: Optional[str] = Field(None, max_length=255)
    labels: Optional[List[str]] = Field(None, max_length=20)
    
    @field_validator('summary', 'description')
    @classmethod
    def sanitize_content(cls, v):
        if not v:
            return v
        # Sanitize HTML
        v = cls.sanitize_html(v)
        # Check SQL injection
        v = cls.validate_no_sql_injection(v)
        return v
    
    @field_validator('labels')
    @classmethod
    def validate_labels(cls, v):
        if not v:
            return v
        # Max 20 labels, cada uno max 255 chars
        if len(v) > 20:
            raise ValueError("Maximum 20 labels allowed")
        for label in v:
            if len(label) > 255:
                raise ValueError("Label too long (max 255 characters)")
        return v


class JiraSearchIssuesValidator(ToolArgumentValidator):
    """Validador para jira_search_issues."""
    
    jql: str = Field(..., min_length=1, max_length=2048)
    max_results: Optional[int] = Field(default=100, ge=1, le=1000)
    start_at: Optional[int] = Field(default=0, ge=0)
    fields: Optional[List[str]] = Field(None, max_length=50)
    
    @field_validator('jql')
    @classmethod
    def validate_jql(cls, v):
        # Sanitize JQL (basic check)
        v = cls.validate_no_sql_injection(v)
        return v


class JiraUpdateIssueValidator(ToolArgumentValidator):
    """Validador para jira_update_issue."""
    
    issue_key: str = Field(..., pattern="^[A-Z0-9]+-\\d+$")
    summary: Optional[str] = Field(None, max_length=255)
    description: Optional[str] = Field(None, max_length=32768)
    status: Optional[str] = Field(None, max_length=50)
    assignee: Optional[str] = Field(None, max_length=255)
    
    @field_validator('summary', 'description')
    @classmethod
    def sanitize_content(cls, v):
        if not v:
            return v
        v = cls.sanitize_html(v)
        v = cls.validate_no_sql_injection(v)
        return v


# ============================================
# VALIDADORES CONFLUENCE (Fase 4.1)
# ============================================

class ConfluenceCreatePageValidator(ToolArgumentValidator):
    """Validador para confluence_create_page."""
    
    space_key: str = Field(..., min_length=1, max_length=255)
    title: str = Field(..., min_length=1, max_length=255)
    body: str = Field(..., min_length=1, max_length=1048576)  # Max 1MB
    parent_id: Optional[str] = Field(None, max_length=50)
    
    @field_validator('title', 'body')
    @classmethod
    def sanitize_content(cls, v):
        if not v:
            return v
        # Confluence usa HTML, pero sanitizamos scripts
        v = cls.sanitize_html(v)
        return v


class ConfluenceSearchPagesValidator(ToolArgumentValidator):
    """Validador para confluence_search_pages."""
    
    cql: str = Field(..., min_length=1, max_length=2048)
    limit: Optional[int] = Field(default=25, ge=1, le=100)
    start: Optional[int] = Field(default=0, ge=0)
    
    @field_validator('cql')
    @classmethod
    def validate_cql(cls, v):
        v = cls.validate_no_sql_injection(v)
        return v


# ============================================
# VALIDADORES GITHUB (Fase 4.1)
# ============================================

class GitHubSearchCodeValidator(ToolArgumentValidator):
    """Validador para github_search_code."""
    
    query: str = Field(..., min_length=1, max_length=256)
    repo: Optional[str] = Field(None, pattern="^[a-zA-Z0-9_-]+/[a-zA-Z0-9_.-]+$")
    language: Optional[str] = Field(None, max_length=50)
    max_results: Optional[int] = Field(default=30, ge=1, le=100)
    
    @field_validator('query')
    @classmethod
    def sanitize_query(cls, v):
        # Remove potentially dangerous characters
        v = v.strip()
        # No shell injection characters
        if any(char in v for char in ['`', '$', ';', '|', '&', '>', '<']):
            raise ValueError("Invalid characters in query")
        return v


class GitHubCreateIssueValidator(ToolArgumentValidator):
    """Validador para github_create_issue."""
    
    owner: str = Field(..., min_length=1, max_length=39, pattern="^[a-zA-Z0-9_-]+$")
    repo: str = Field(..., min_length=1, max_length=100, pattern="^[a-zA-Z0-9_.-]+$")
    title: str = Field(..., min_length=1, max_length=256)
    body: Optional[str] = Field(None, max_length=65536)  # 64KB
    labels: Optional[List[str]] = Field(None, max_length=20)
    assignees: Optional[List[str]] = Field(None, max_length=10)
    
    @field_validator('title', 'body')
    @classmethod
    def sanitize_content(cls, v):
        if not v:
            return v
        v = cls.sanitize_html(v)
        return v


# ============================================
# REGISTRO DE VALIDADORES (Fase 4.1)
# ============================================

TOOL_VALIDATORS: Dict[str, type[ToolArgumentValidator]] = {
    # Jira
    "jira_create_issue": JiraCreateIssueValidator,
    "jira_search_issues": JiraSearchIssuesValidator,
    "jira_update_issue": JiraUpdateIssueValidator,
    "jira_get_issue": ToolArgumentValidator,  # Validación básica
    "jira_add_comment": ToolArgumentValidator,
    "jira_get_transitions": ToolArgumentValidator,
    "jira_transition_issue": ToolArgumentValidator,
    
    # Confluence
    "confluence_create_page": ConfluenceCreatePageValidator,
    "confluence_search_pages": ConfluenceSearchPagesValidator,
    "confluence_get_page": ToolArgumentValidator,
    "confluence_update_page": ToolArgumentValidator,
    
    # GitHub
    "github_search_code": GitHubSearchCodeValidator,
    "github_create_issue": GitHubCreateIssueValidator,
    "github_get_issue": ToolArgumentValidator,
    "github_list_repos": ToolArgumentValidator,
}


def get_validator(tool_name: str) -> Optional[type[ToolArgumentValidator]]:
    """Obtiene el validador para una herramienta.
    
    Args:
        tool_name: Nombre de la herramienta
        
    Returns:
        Clase validadora o None si no hay validador específico
    """
    return TOOL_VALIDATORS.get(tool_name)


def validate_tool_arguments(tool_name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
    """Valida y sanitiza los argumentos de una herramienta.
    
    Args:
        tool_name: Nombre de la herramienta
        arguments: Argumentos a validar
        
    Returns:
        Argumentos validados y sanitizados
        
    Raises:
        ValidationError: Si los argumentos son inválidos
        
    Example:
        >>> validated = validate_tool_arguments(
        ...     "jira_create_issue",
        ...     {"project_key": "TEST", "summary": "Bug", "issue_type": "Bug"}
        ... )
    """
    validator_class = get_validator(tool_name)
    
    if validator_class is None:
        # No hay validador específico, retornar sin cambios
        return arguments
    
    # Validar con Pydantic
    validated_model = validator_class(**arguments)
    
    # Retornar como dict
    return validated_model.model_dump(exclude_none=True)
