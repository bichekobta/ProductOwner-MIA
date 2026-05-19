"""Utility helpers for normalizing and formatting risk information."""

from __future__ import annotations

from typing import Any, List

from ..schemas import Risk

DEFAULT_RISK_NAME = "Riesgo sin nombre"


def _clean_optional(value: Any) -> str | None:
    """Return stripped string or None."""
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def normalize_risk_entries(raw_risks: Any) -> List[Risk]:
    """Normalize arbitrary risk structures into Risk models."""
    if not raw_risks:
        return []

    normalized: List[Risk] = []

    for entry in raw_risks:
        if isinstance(entry, Risk):
            normalized.append(entry)
            continue

        if isinstance(entry, dict):
            name = (
                entry.get("name")
                or entry.get("title")
                or entry.get("summary")
                or entry.get("id")
                or DEFAULT_RISK_NAME
            )
            description = (
                entry.get("description")
                or entry.get("details")
                or entry.get("risk")
                or ""
            )
            impact = entry.get("impact") or entry.get("severity")
            likelihood = entry.get("likelihood") or entry.get("probability")
            mitigation = entry.get("mitigation") or entry.get("mitigation_plan")
        else:
            text = str(entry).strip()
            name = text or DEFAULT_RISK_NAME
            description = "" if text else ""
            impact = likelihood = mitigation = None

        normalized.append(
            Risk(
                name=(name or DEFAULT_RISK_NAME).strip() or DEFAULT_RISK_NAME,
                description=description.strip(),
                impact=_clean_optional(impact),
                likelihood=_clean_optional(likelihood),
                mitigation=_clean_optional(mitigation),
            )
        )

    return normalized


def risks_to_text_list(raw_risks: Any) -> List[str]:
    """Render risks as human-readable bullet strings."""
    risks = normalize_risk_entries(raw_risks)
    if not risks:
        return []

    formatted: List[str] = []
    for risk in risks:
        parts = [risk.name]
        details: List[str] = []

        if risk.description:
            details.append(risk.description.strip())
        if risk.impact:
            details.append(f"Impacto: {risk.impact}")
        if risk.likelihood:
            details.append(f"Probabilidad: {risk.likelihood}")
        if risk.mitigation:
            details.append(f"Mitigación: {risk.mitigation}")

        if details:
            parts.append(" - ".join(details))

        formatted.append(" ".join(parts))

    return formatted
