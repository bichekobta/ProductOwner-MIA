"""
Modelos Pydantic para el sistema de retrieval de contexto robusto.

Define los schemas del structured output del Planner (Gemini),
enums de intenciones y tipos de fuentes, y modelos de contexto.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ============================================================================
# ENUMS BÁSICOS
# ============================================================================

class QueryIntent(str, Enum):
    """Intención principal detectada en la query del usuario."""

    DOC_RECENT_ATTACHMENT = "DOC_RECENT_ATTACHMENT"
    """El usuario pregunta sobre un documento recién adjuntado"""

    DOC_PROJECT_BASE = "DOC_PROJECT_BASE"
    """Pregunta sobre documentos base del proyecto (cronograma, contrato, etc.)"""

    PROJECT_SUMMARY = "PROJECT_SUMMARY"
    """Solicita resumen general del proyecto"""

    CONVERSATION_RECALL = "CONVERSATION_RECALL"
    """Busca información de la conversación previa"""

    GENERIC_QA = "GENERIC_QA"
    """Pregunta genérica que puede requerir múltiples fuentes"""


class SourceType(str, Enum):
    """Tipos de fuentes de información disponibles."""

    PROJECT_DESCRIPTION = "PROJECT_DESCRIPTION"
    """Descripción breve del proyecto (project_description.txt)"""

    PROJECT_DOCS = "PROJECT_DOCS"
    """Documentos base del proyecto (cronograma, contrato, propuesta, etc.)"""

    CONVERSATION_ATTACHMENT = "CONVERSATION_ATTACHMENT"
    """Documentos adjuntos durante la conversación"""

    CONVERSATION_HISTORY = "CONVERSATION_HISTORY"
    """Historial de mensajes de la conversación"""

    BACKLOG = "BACKLOG"
    """Backlog estructurado del proyecto (épicas, historias, tareas técnicas)"""

    GLOBAL_PROJECT = "GLOBAL_PROJECT"
    """Fuente genérica/fallback que combina múltiples fuentes"""


class UseSource(str, Enum):
    """Indicador de si usar o no una fuente."""

    YES = "YES"
    NO = "NO"
    MAYBE = "MAYBE"


class DocumentScope(str, Enum):
    """Ámbito de búsqueda en documentos."""

    ALL = "ALL"
    """Buscar en todos los documentos"""

    BY_NAME = "BY_NAME"
    """Buscar por nombre de archivo específico"""

    BY_TYPE = "BY_TYPE"
    """Buscar por tipo de documento"""

    RECENT = "RECENT"
    """Solo documentos recientes"""


# ============================================================================
# STRUCTURED OUTPUT DEL PLANNER
# ============================================================================

class SourcePlan(BaseModel):
    """Plan de uso para una fuente específica."""

    type: SourceType = Field(..., description="Tipo de fuente")

    use: UseSource = Field(
        ...,
        description="Si usar esta fuente: YES, NO o MAYBE"
    )

    doc_scope: Optional[DocumentScope] = Field(
        None,
        description="Ámbito de búsqueda (solo para PROJECT_DOCS y CONVERSATION_ATTACHMENT)"
    )

    query_for_source: str = Field(
        "",
        description="Query reescrita específica para esta fuente"
    )

    use_last_attachment: bool = Field(
        False,
        description="Si usar el último adjunto (solo para CONVERSATION_ATTACHMENT)"
    )

    candidate_filenames: List[str] = Field(
        default_factory=list,
        description="Nombres de archivo candidatos (ambiguos/aproximados)"
    )

    candidate_doc_types: List[str] = Field(
        default_factory=list,
        description="Tipos de documento candidatos (cronograma, propuesta, etc.)"
    )


class RetrievalPlan(BaseModel):
    """Plan completo generado por el Planner LLM (Gemini Structured Output)."""

    intent: QueryIntent = Field(
        ...,
        description="Intención principal detectada en la query"
    )

    global_query_rewrite: str = Field(
        ...,
        description="Query reescrita globalmente para búsqueda semántica"
    )

    sources: List[SourcePlan] = Field(
        default_factory=list,
        description="Plan de uso para cada fuente"
    )

    reasoning: Optional[str] = Field(
        None,
        description="Razonamiento del planner (opcional, para debugging)"
    )


# ============================================================================
# MODELOS DE CONTEXTO
# ============================================================================

class ContextItem(BaseModel):
    """Un item de contexto recuperado."""

    source_type: str = Field(
        ...,
        description="Tipo de fuente: PROJECT_DOC, CONVERSATION_ATTACHMENT, etc."
    )

    score: Optional[float] = Field(
        None,
        description="Score de relevancia (0-1), None si no aplica"
    )

    chunk_text: str = Field(
        ...,
        description="Texto del chunk recuperado"
    )

    project_id: str = Field(
        ...,
        description="ID del proyecto"
    )

    conversation_id: Optional[str] = Field(
        None,
        description="ID de conversación (si aplica)"
    )

    session_id: Optional[str] = Field(
        None,
        description="ID de sesión (si aplica)"
    )

    filename: Optional[str] = Field(
        None,
        description="Nombre del archivo fuente"
    )

    chunk_index: int = Field(
        ...,
        description="Índice del chunk dentro del documento"
    )

    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Metadata adicional del punto Qdrant"
    )


class RetrievedContext(BaseModel):
    """Contexto completo recuperado para el agente."""

    intent: QueryIntent = Field(
        ...,
        description="Intención detectada"
    )

    items: List[ContextItem] = Field(
        default_factory=list,
        description="Items de contexto recuperados"
    )

    plan: RetrievalPlan = Field(
        ...,
        description="Plan original usado para recuperar el contexto"
    )

    total_items: int = Field(
        0,
        description="Total de items recuperados"
    )

    retrieval_timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp de la recuperación"
    )


# ============================================================================
# MODELOS PARA QDRANT
# ============================================================================

class QdrantFilter(BaseModel):
    """Filtro para búsquedas en Qdrant."""

    must: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Condiciones que deben cumplirse (AND)"
    )

    should: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Condiciones opcionales (OR)"
    )

    must_not: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Condiciones que no deben cumplirse"
    )


class QdrantSearchRequest(BaseModel):
    """Request para búsqueda semántica en Qdrant."""

    collection_name: str = Field(..., description="Nombre de la colección")
    query_vector: List[float] = Field(..., description="Vector de búsqueda")
    filter: Optional[QdrantFilter] = Field(None, description="Filtros a aplicar")
    limit: int = Field(10, description="Número máximo de resultados")
    score_threshold: Optional[float] = Field(None, description="Umbral mínimo de score")
    offset: int = Field(0, description="Offset para paginación")


class QdrantScrollRequest(BaseModel):
    """Request para scroll (listado sin semántica) en Qdrant."""

    collection_name: str = Field(..., description="Nombre de la colección")
    filter: Optional[QdrantFilter] = Field(None, description="Filtros a aplicar")
    limit: int = Field(100, description="Número máximo de resultados")
    offset: Optional[str] = Field(None, description="Offset para paginación")
    with_payload: bool = Field(True, description="Si incluir payload")
    with_vectors: bool = Field(False, description="Si incluir vectores")


class QdrantPoint(BaseModel):
    """Punto recuperado de Qdrant."""

    id: str = Field(..., description="ID del punto")
    score: Optional[float] = Field(None, description="Score de relevancia")
    payload: Dict[str, Any] = Field(default_factory=dict, description="Payload del punto")
    vector: Optional[List[float]] = Field(None, description="Vector (si solicitado)")


# ============================================================================
# MODELOS PARA PLANNER INPUT
# ============================================================================

class PlannerInput(BaseModel):
    """Input para el Planner LLM."""

    user_query: str = Field(
        ...,
        description="Query original del usuario"
    )

    project_brief: Optional[str] = Field(
        None,
        description="Descripción breve del proyecto"
    )

    has_project_docs: bool = Field(
        False,
        description="Si hay documentos base del proyecto"
    )

    project_doc_names: List[str] = Field(
        default_factory=list,
        description="Nombres de documentos base disponibles"
    )

    has_conversation_attachments: bool = Field(
        False,
        description="Si hay adjuntos en la conversación"
    )

    conversation_attachment_names: List[str] = Field(
        default_factory=list,
        description="Nombres de adjuntos en la conversación"
    )

    last_attachment_info: Optional[Dict[str, Any]] = Field(
        None,
        description="Info del último adjunto (filename, uploaded_at, etc.)"
    )

    has_conversation_history: bool = Field(
        False,
        description="Si hay historial significativo de conversación"
    )

    conversation_turn_count: int = Field(
        0,
        description="Número de turnos en la conversación"
    )

    current_agent: Optional[str] = Field(
        None,
        description="Agente actual (owner, architect, developer) - usado para determinar si incluir backlog"
    )

    has_backlog: bool = Field(
        False,
        description="Si hay backlog estructurado disponible en Qdrant"
    )
