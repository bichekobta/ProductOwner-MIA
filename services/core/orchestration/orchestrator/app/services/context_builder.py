"""
ContextBuilder - Ensambla el contexto final para los agentes.

Toma los ContextItem recuperados y los estructura en el formato
esperado por los agentes, aplicando:
- Re-ranking opcional
- Condensación/resumen opcional
- Priorización
- Límites de tokens
"""

from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from .retrieval_models import ContextItem, QueryIntent, RetrievalPlan

logger = logging.getLogger(__name__)

MAX_CONTEXT_ITEMS = 30
MAX_CONTEXT_CHARS = 30000


class ContextBuilder:
    """Constructor de contexto final para agentes."""

    def __init__(self):
        """Inicializa el builder."""
        pass

    def build_context(
        self,
        items: List[ContextItem],
        plan: RetrievalPlan,
        max_items: int = MAX_CONTEXT_ITEMS,
        max_chars: int = MAX_CONTEXT_CHARS,
    ) -> Dict[str, Any]:
        """
        Construye el contexto final para el agente.

        Args:
            items: Items recuperados
            plan: Plan original de retrieval
            max_items: Máximo número de items
            max_chars: Máximo caracteres totales

        Returns:
            Dict con el contexto estructurado
        """
        logger.info(
            "[ContextBuilder] Building context | items=%d | intent=%s",
            len(items),
            plan.intent.value,
        )

        # Priorizar items según intención
        prioritized_items = self._prioritize_items(items, plan)

        # Aplicar límites
        limited_items = self._apply_limits(prioritized_items, max_items, max_chars)

        # Agrupar por tipo de fuente
        grouped = self._group_by_source(limited_items)

        # Construir contexto final
        context = {
            "intent": plan.intent.value,
            "retrieved_context": [item.model_dump() for item in limited_items],
            "by_source": grouped,
            "total_items": len(limited_items),
            "total_chars": sum(len(item.chunk_text) for item in limited_items),
            "plan": {
                "global_query_rewrite": plan.global_query_rewrite,
                "sources_used": [
                    s.type.value for s in plan.sources if s.use.value == "YES"
                ],
            },
        }

        logger.info(
            "[ContextBuilder] ✅ Context built | final_items=%d | chars=%d | sources=%d",
            context["total_items"],
            context["total_chars"],
            len(context["by_source"]),
        )

        return context

    def _prioritize_items(
        self, items: List[ContextItem], plan: RetrievalPlan
    ) -> List[ContextItem]:
        """
        Prioriza items según la intención y scores.

        Args:
            items: Items originales
            plan: Plan de retrieval

        Returns:
            Items priorizados (ordenados)
        """
        # Asignar prioridad a cada item
        for item in items:
            priority = self._calculate_priority(item, plan)
            item.metadata["priority"] = priority

        # Ordenar por prioridad (descendente)
        sorted_items = sorted(
            items,
            key=lambda x: x.metadata.get("priority", 0.0),
            reverse=True,
        )

        return sorted_items

    def _calculate_priority(self, item: ContextItem, plan: RetrievalPlan) -> float:
        """
        Calcula prioridad de un item.

        La prioridad combina:
        - Score semántico (si existe)
        - Tipo de fuente según intención
        - Recencia (para attachments)

        Args:
            item: Item a evaluar
            plan: Plan de retrieval

        Returns:
            Score de prioridad (0-1)
        """
        base_score = item.score if item.score is not None else 0.5

        # Bonus según intención
        source_bonus = 0.0

        if plan.intent == QueryIntent.DOC_RECENT_ATTACHMENT:
            if item.source_type == "CONVERSATION_ATTACHMENT":
                source_bonus = 0.3
        elif plan.intent == QueryIntent.DOC_PROJECT_BASE:
            if item.source_type == "PROJECT_DOCS":
                source_bonus = 0.3
        elif plan.intent == QueryIntent.PROJECT_SUMMARY:
            if item.source_type in ["PROJECT_DESCRIPTION", "PROJECT_DOCS"]:
                source_bonus = 0.2
        elif plan.intent == QueryIntent.CONVERSATION_RECALL:
            if item.source_type == "CONVERSATION_HISTORY":
                source_bonus = 0.3

        # Bonus por metadata específica
        metadata_bonus = 0.0
        if item.metadata.get("uploaded_by") == "user":
            metadata_bonus += 0.1
        if item.metadata.get("source") == "project_creation":
            metadata_bonus += 0.05

        # Combinar
        priority = min(1.0, base_score + source_bonus + metadata_bonus)

        return priority

    def _apply_limits(
        self,
        items: List[ContextItem],
        max_items: int,
        max_chars: int,
    ) -> List[ContextItem]:
        """
        Aplica límites de items y caracteres.

        Args:
            items: Items priorizados
            max_items: Máximo número de items
            max_chars: Máximo caracteres totales

        Returns:
            Items limitados
        """
        limited = []
        total_chars = 0

        for item in items:
            # Límite de items
            if len(limited) >= max_items:
                break

            # Límite de caracteres
            item_chars = len(item.chunk_text)
            if total_chars + item_chars > max_chars:
                # Intentar incluir parcialmente
                remaining = max_chars - total_chars
                if remaining > 200:  # Mínimo útil
                    # Truncar chunk
                    truncated_item = item.model_copy()
                    truncated_item.chunk_text = item.chunk_text[:remaining] + "..."
                    truncated_item.metadata["truncated"] = True
                    limited.append(truncated_item)
                break

            limited.append(item)
            total_chars += item_chars

        logger.debug(
            "[ContextBuilder] Limits applied | original=%d | limited=%d | chars=%d/%d",
            len(items),
            len(limited),
            total_chars,
            max_chars,
        )

        return limited

    def _group_by_source(
        self, items: List[ContextItem]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Agrupa items por tipo de fuente.

        Args:
            items: Items a agrupar

        Returns:
            Dict con items agrupados por source_type
        """
        grouped: Dict[str, List[Dict[str, Any]]] = {}

        for item in items:
            source_type = item.source_type
            if source_type not in grouped:
                grouped[source_type] = []

            grouped[source_type].append(item.model_dump())

        return grouped

    def build_context_summary(self, items: List[ContextItem]) -> str:
        """
        Genera un resumen textual del contexto (útil para logging).

        Args:
            items: Items del contexto

        Returns:
            String con resumen
        """
        if not items:
            return "No context items"

        lines = [f"Context summary ({len(items)} items):"]

        # Agrupar por fuente
        by_source: Dict[str, int] = {}
        for item in items:
            by_source[item.source_type] = by_source.get(item.source_type, 0) + 1

        for source, count in sorted(by_source.items()):
            lines.append(f"  - {source}: {count} items")

        # Stats
        total_chars = sum(len(item.chunk_text) for item in items)
        avg_score = sum(item.score for item in items if item.score is not None) / max(
            1,
            sum(1 for item in items if item.score is not None),
        )

        lines.append(f"  Total chars: {total_chars}")
        lines.append(f"  Avg score: {avg_score:.3f}")

        return "\n".join(lines)


# Singleton global
_context_builder: Optional[ContextBuilder] = None


def get_context_builder() -> ContextBuilder:
    """Obtiene la instancia singleton del builder."""
    global _context_builder
    if _context_builder is None:
        _context_builder = ContextBuilder()
    return _context_builder
