"""Quality Gates System for IA-Factory.

Implements automated quality validation for each phase of the development workflow,
ensuring deliverables meet standards before phase transitions.
Integrates with HandoffManager and SessionManager for complete quality assurance.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple, Union

from pydantic import BaseModel, Field

# Add project root to path for imports
project_root = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../../..")
)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

try:
    from libs.common.config import ConfigManager
except ImportError:
    # Fallback for when common libs are not available
    class ConfigManager:
        @staticmethod
        def get_env(key: str, default: str = None, required: bool = False) -> str:
            value = os.getenv(key, default)
            if required and not value:
                raise ValueError(f"Required environment variable {key} not set")
            return value


class QualityLevel(str, Enum):
    """Quality validation levels."""

    BASIC = "basic"
    STANDARD = "standard"
    STRICT = "strict"


class ValidationResult(str, Enum):
    """Validation result status."""

    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    SKIPPED = "skipped"


class QualityGateType(str, Enum):
    """Types of quality gates."""

    COMPLETENESS = "completeness"
    CONTENT_QUALITY = "content_quality"
    STAKEHOLDER_APPROVAL = "stakeholder_approval"
    TECHNICAL_VALIDATION = "technical_validation"
    TESTING_COVERAGE = "testing_coverage"
    DOCUMENTATION = "documentation"


class QualityGateRule(BaseModel):
    """Individual quality gate rule."""

    rule_id: str = Field(..., description="Unique rule identifier")
    name: str = Field(..., description="Human-readable rule name")
    description: str = Field(..., description="Rule description")
    gate_type: QualityGateType = Field(..., description="Type of quality gate")
    required_level: QualityLevel = Field(
        default=QualityLevel.STANDARD, description="Required quality level"
    )
    weight: float = Field(default=1.0, description="Rule weight for scoring (0.0-1.0)")
    enabled: bool = Field(default=True, description="Whether rule is enabled")


class QualityValidation(BaseModel):
    """Quality validation result for a single rule."""

    rule_id: str = Field(..., description="Rule identifier")
    result: ValidationResult = Field(..., description="Validation result")
    score: float = Field(..., description="Validation score (0.0-1.0)")
    message: str = Field(..., description="Validation message")
    details: Dict[str, Any] = Field(
        default_factory=dict, description="Additional validation details"
    )
    timestamp: datetime = Field(
        default_factory=datetime.now, description="Validation timestamp"
    )


class PhaseQualityReport(BaseModel):
    """Quality report for a complete phase."""

    phase: str = Field(..., description="Phase name (owner/architect/developer)")
    overall_score: float = Field(..., description="Overall quality score (0.0-1.0)")
    passed: bool = Field(..., description="Whether phase passed quality gates")
    validations: List[QualityValidation] = Field(
        default_factory=list, description="Individual validations"
    )
    summary: str = Field(..., description="Quality report summary")
    recommendations: List[str] = Field(
        default_factory=list, description="Improvement recommendations"
    )
    timestamp: datetime = Field(
        default_factory=datetime.now, description="Report timestamp"
    )


class QualityGatesManager:
    """Manages quality gates for all phases of the development workflow."""

    def __init__(self, session_manager=None):
        """Initialize Quality Gates Manager.

        Args:
            session_manager: Optional SessionManager instance for integration
        """
        self.session_manager = session_manager
        self.quality_level = QualityLevel(
            ConfigManager.get_env("QUALITY_LEVEL", QualityLevel.STANDARD.value)
        )

        # Initialize phase-specific rules
        self._owner_rules = self._initialize_owner_rules()
        self._architect_rules = self._initialize_architect_rules()
        self._developer_rules = self._initialize_developer_rules()

    def _initialize_owner_rules(self) -> List[QualityGateRule]:
        """Initialize quality rules for Owner phase."""
        return [
            QualityGateRule(
                rule_id="owner_requirements_clarity",
                name="Requirements Clarity",
                description="Requirements must be clear, specific, and actionable",
                gate_type=QualityGateType.CONTENT_QUALITY,
                weight=0.3,
            ),
            QualityGateRule(
                rule_id="owner_user_stories_complete",
                name="User Stories Completeness",
                description="All user stories must have acceptance criteria",
                gate_type=QualityGateType.COMPLETENESS,
                weight=0.25,
            ),
            QualityGateRule(
                rule_id="owner_stakeholder_approval",
                name="Stakeholder Approval",
                description="Requirements must be approved by stakeholders",
                gate_type=QualityGateType.STAKEHOLDER_APPROVAL,
                weight=0.25,
            ),
            QualityGateRule(
                rule_id="owner_business_value",
                name="Business Value Definition",
                description="Business value and success metrics must be defined",
                gate_type=QualityGateType.CONTENT_QUALITY,
                weight=0.2,
            ),
        ]

    def _initialize_architect_rules(self) -> List[QualityGateRule]:
        """Initialize quality rules for Architect phase."""
        return [
            QualityGateRule(
                rule_id="architect_technical_spec_complete",
                name="Technical Specification Completeness",
                description="Technical specification must cover all requirements",
                gate_type=QualityGateType.COMPLETENESS,
                weight=0.25,
            ),
            QualityGateRule(
                rule_id="architect_architecture_diagram",
                name="Architecture Diagram Quality",
                description="Architecture diagram must be clear and comprehensive",
                gate_type=QualityGateType.TECHNICAL_VALIDATION,
                weight=0.2,
            ),
            QualityGateRule(
                rule_id="architect_database_design",
                name="Database Design Validation",
                description="Database schema must be normalized and efficient",
                gate_type=QualityGateType.TECHNICAL_VALIDATION,
                weight=0.2,
            ),
            QualityGateRule(
                rule_id="architect_api_contracts",
                name="API Contracts Definition",
                description="API contracts must be well-defined with proper documentation",
                gate_type=QualityGateType.TECHNICAL_VALIDATION,
                weight=0.2,
            ),
            QualityGateRule(
                rule_id="architect_technology_stack",
                name="Technology Stack Justification",
                description="Technology choices must be justified and appropriate",
                gate_type=QualityGateType.CONTENT_QUALITY,
                weight=0.15,
            ),
        ]

    def _initialize_developer_rules(self) -> List[QualityGateRule]:
        """Initialize quality rules for Developer phase."""
        return [
            QualityGateRule(
                rule_id="developer_working_code",
                name="Working Code Implementation",
                description="Code must be functional and meet requirements",
                gate_type=QualityGateType.TECHNICAL_VALIDATION,
                weight=0.3,
            ),
            QualityGateRule(
                rule_id="developer_unit_tests",
                name="Unit Test Coverage",
                description="Unit tests must cover critical functionality",
                gate_type=QualityGateType.TESTING_COVERAGE,
                weight=0.25,
            ),
            QualityGateRule(
                rule_id="developer_integration_tests",
                name="Integration Test Coverage",
                description="Integration tests must validate system interactions",
                gate_type=QualityGateType.TESTING_COVERAGE,
                weight=0.2,
            ),
            QualityGateRule(
                rule_id="developer_documentation",
                name="Code Documentation Quality",
                description="Code must be well-documented with clear comments",
                gate_type=QualityGateType.DOCUMENTATION,
                weight=0.15,
            ),
            QualityGateRule(
                rule_id="developer_deployment_config",
                name="Deployment Configuration",
                description="Deployment configuration must be complete and tested",
                gate_type=QualityGateType.TECHNICAL_VALIDATION,
                weight=0.1,
            ),
        ]

    def get_phase_rules(self, phase: str) -> List[QualityGateRule]:
        """Get quality rules for a specific phase.

        Args:
            phase: Phase name (owner/architect/developer)

        Returns:
            List of quality rules for the phase
        """
        phase_rules = {
            "owner": self._owner_rules,
            "architect": self._architect_rules,
            "developer": self._developer_rules,
        }

        return phase_rules.get(phase.lower(), [])

    def validate_deliverable(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> QualityValidation:
        """Validate a single deliverable against a quality rule.

        Args:
            rule: Quality rule to validate against
            deliverable: Deliverable content to validate
            context: Optional context for validation

        Returns:
            Quality validation result
        """
        context = context or {}

        try:
            # Route to specific validation method based on rule type
            if rule.gate_type == QualityGateType.COMPLETENESS:
                return self._validate_completeness(rule, deliverable, context)
            elif rule.gate_type == QualityGateType.CONTENT_QUALITY:
                return self._validate_content_quality(rule, deliverable, context)
            elif rule.gate_type == QualityGateType.STAKEHOLDER_APPROVAL:
                return self._validate_stakeholder_approval(rule, deliverable, context)
            elif rule.gate_type == QualityGateType.TECHNICAL_VALIDATION:
                return self._validate_technical_aspects(rule, deliverable, context)
            elif rule.gate_type == QualityGateType.TESTING_COVERAGE:
                return self._validate_testing_coverage(rule, deliverable, context)
            elif rule.gate_type == QualityGateType.DOCUMENTATION:
                return self._validate_documentation(rule, deliverable, context)
            else:
                return QualityValidation(
                    rule_id=rule.rule_id,
                    result=ValidationResult.SKIPPED,
                    score=0.0,
                    message=f"Unknown validation type: {rule.gate_type}",
                )

        except Exception as e:
            return QualityValidation(
                rule_id=rule.rule_id,
                result=ValidationResult.FAILED,
                score=0.0,
                message=f"Validation error: {str(e)}",
                details={"error": str(e)},
            )

    def _validate_completeness(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate deliverable completeness."""
        content = deliverable.get("content", "")
        deliverable_type = deliverable.get("type", "")

        # Basic completeness checks
        if not content or len(content.strip()) < 10:
            return QualityValidation(
                rule_id=rule.rule_id,
                result=ValidationResult.FAILED,
                score=0.0,
                message="Deliverable content is too short or empty",
            )

        # Rule-specific completeness validation
        if rule.rule_id == "owner_user_stories_complete":
            return self._validate_user_stories_completeness(rule, deliverable, context)
        elif rule.rule_id == "architect_technical_spec_complete":
            return self._validate_technical_spec_completeness(
                rule, deliverable, context
            )

        # Default completeness validation
        score = min(1.0, len(content.strip()) / 100.0)  # Basic length-based scoring

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED if score >= 0.7 else ValidationResult.WARNING
            ),
            score=score,
            message=f"Completeness score: {score:.2f}",
        )

    def _validate_content_quality(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate content quality."""
        content = deliverable.get("content", "")

        # Basic quality indicators
        quality_score = 0.0
        quality_factors = []

        # Length check
        if len(content.strip()) > 50:
            quality_score += 0.3
            quality_factors.append("Adequate length")

        # Structure check (basic)
        if any(
            marker in content.lower()
            for marker in ["requirements:", "description:", "acceptance criteria:"]
        ):
            quality_score += 0.3
            quality_factors.append("Structured content")

        # Clarity check (basic keyword analysis)
        clarity_keywords = [
            "must",
            "should",
            "will",
            "shall",
            "specific",
            "clear",
            "defined",
        ]
        if any(keyword in content.lower() for keyword in clarity_keywords):
            quality_score += 0.4
            quality_factors.append("Clear language")

        result = (
            ValidationResult.PASSED
            if quality_score >= 0.7
            else (
                ValidationResult.WARNING
                if quality_score >= 0.4
                else ValidationResult.FAILED
            )
        )

        return QualityValidation(
            rule_id=rule.rule_id,
            result=result,
            score=quality_score,
            message=f"Quality factors: {', '.join(quality_factors) if quality_factors else 'None identified'}",
            details={
                "factors": quality_factors,
                "score_breakdown": {"length": 0.3, "structure": 0.3, "clarity": 0.4},
            },
        )

    def _validate_stakeholder_approval(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate stakeholder approval."""
        # Check for approval indicators in deliverable
        content = deliverable.get("content", "").lower()
        metadata = deliverable.get("metadata", {})

        approval_indicators = [
            "approved",
            "signed off",
            "stakeholder approval",
            "reviewed and approved",
            "acceptance confirmed",
        ]

        has_approval = any(indicator in content for indicator in approval_indicators)
        has_approval_metadata = metadata.get("stakeholder_approved", False)

        if has_approval or has_approval_metadata:
            return QualityValidation(
                rule_id=rule.rule_id,
                result=ValidationResult.PASSED,
                score=1.0,
                message="Stakeholder approval confirmed",
            )
        else:
            return QualityValidation(
                rule_id=rule.rule_id,
                result=ValidationResult.WARNING,
                score=0.5,
                message="Stakeholder approval not explicitly confirmed",
                details={"recommendation": "Ensure stakeholder sign-off is documented"},
            )

    def _validate_technical_aspects(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate technical aspects of deliverables."""
        content = deliverable.get("content", "")
        deliverable_type = deliverable.get("type", "")

        # Technical validation based on rule
        if rule.rule_id == "architect_architecture_diagram":
            return self._validate_architecture_diagram(rule, deliverable, context)
        elif rule.rule_id == "architect_database_design":
            return self._validate_database_design(rule, deliverable, context)
        elif rule.rule_id == "architect_api_contracts":
            return self._validate_api_contracts(rule, deliverable, context)
        elif rule.rule_id == "developer_working_code":
            return self._validate_working_code(rule, deliverable, context)
        elif rule.rule_id == "developer_deployment_config":
            return self._validate_deployment_config(rule, deliverable, context)

        # Default technical validation
        technical_keywords = [
            "architecture",
            "design",
            "implementation",
            "specification",
            "api",
            "database",
            "schema",
            "endpoint",
            "service",
        ]

        keyword_score = sum(
            1 for keyword in technical_keywords if keyword in content.lower()
        ) / len(technical_keywords)

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED
                if keyword_score >= 0.3
                else ValidationResult.WARNING
            ),
            score=min(1.0, keyword_score * 2),
            message=f"Technical content score: {keyword_score:.2f}",
        )

    def _validate_testing_coverage(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate testing coverage."""
        content = deliverable.get("content", "")

        testing_indicators = [
            "test",
            "testing",
            "unit test",
            "integration test",
            "coverage",
            "test case",
            "assertion",
            "mock",
        ]

        test_score = sum(
            1 for indicator in testing_indicators if indicator in content.lower()
        ) / len(testing_indicators)

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED
                if test_score >= 0.3
                else ValidationResult.WARNING
            ),
            score=min(1.0, test_score * 2),
            message=f"Testing coverage indicators: {test_score:.2f}",
        )

    def _validate_documentation(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate documentation quality."""
        content = deliverable.get("content", "")

        doc_indicators = [
            "documentation",
            "comment",
            "readme",
            "guide",
            "instruction",
            "example",
            "usage",
            "description",
        ]

        doc_score = sum(
            1 for indicator in doc_indicators if indicator in content.lower()
        ) / len(doc_indicators)

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED
                if doc_score >= 0.2
                else ValidationResult.WARNING
            ),
            score=min(1.0, doc_score * 3),
            message=f"Documentation quality score: {doc_score:.2f}",
        )

    # Specific validation methods for complex rules
    def _validate_user_stories_completeness(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate user stories have acceptance criteria."""
        content = deliverable.get("content", "").lower()

        required_elements = [
            "user story",
            "acceptance criteria",
            "as a",
            "i want",
            "so that",
        ]
        found_elements = [elem for elem in required_elements if elem in content]

        completeness_score = len(found_elements) / len(required_elements)

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED
                if completeness_score >= 0.8
                else ValidationResult.WARNING
            ),
            score=completeness_score,
            message=f"User story elements found: {', '.join(found_elements)}",
            details={
                "found_elements": found_elements,
                "missing_elements": list(set(required_elements) - set(found_elements)),
            },
        )

    def _validate_technical_spec_completeness(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate technical specification completeness."""
        content = deliverable.get("content", "").lower()

        required_sections = [
            "architecture",
            "database",
            "api",
            "technology stack",
            "deployment",
            "security",
            "performance",
        ]
        found_sections = [
            section for section in required_sections if section in content
        ]

        completeness_score = len(found_sections) / len(required_sections)

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED
                if completeness_score >= 0.7
                else ValidationResult.WARNING
            ),
            score=completeness_score,
            message=f"Technical spec sections: {len(found_sections)}/{len(required_sections)}",
            details={"found_sections": found_sections},
        )

    def _validate_architecture_diagram(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate architecture diagram quality."""
        content = deliverable.get("content", "")

        # Check for diagram-related content
        diagram_indicators = [
            "diagram",
            "architecture",
            "component",
            "service",
            "flow",
            "connection",
            "interface",
            "layer",
        ]

        diagram_score = sum(
            1 for indicator in diagram_indicators if indicator in content.lower()
        ) / len(diagram_indicators)

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED
                if diagram_score >= 0.4
                else ValidationResult.WARNING
            ),
            score=min(1.0, diagram_score * 1.5),
            message=f"Architecture diagram elements: {diagram_score:.2f}",
        )

    def _validate_database_design(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate database design quality."""
        content = deliverable.get("content", "").lower()

        db_elements = [
            "table",
            "schema",
            "relationship",
            "primary key",
            "foreign key",
            "index",
            "constraint",
            "normalization",
        ]

        db_score = sum(1 for element in db_elements if element in content) / len(
            db_elements
        )

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED if db_score >= 0.4 else ValidationResult.WARNING
            ),
            score=min(1.0, db_score * 1.5),
            message=f"Database design elements: {db_score:.2f}",
        )

    def _validate_api_contracts(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate API contracts definition."""
        content = deliverable.get("content", "").lower()

        api_elements = [
            "endpoint",
            "api",
            "request",
            "response",
            "parameter",
            "header",
            "status code",
            "documentation",
        ]

        api_score = sum(1 for element in api_elements if element in content) / len(
            api_elements
        )

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED
                if api_score >= 0.4
                else ValidationResult.WARNING
            ),
            score=min(1.0, api_score * 1.5),
            message=f"API contract elements: {api_score:.2f}",
        )

    def _validate_working_code(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate working code implementation."""
        content = deliverable.get("content", "")

        # Check for code-related indicators
        code_indicators = [
            "function",
            "class",
            "method",
            "implementation",
            "code",
            "algorithm",
            "logic",
            "variable",
        ]

        code_score = sum(
            1 for indicator in code_indicators if indicator in content.lower()
        ) / len(code_indicators)

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED
                if code_score >= 0.3
                else ValidationResult.WARNING
            ),
            score=min(1.0, code_score * 2),
            message=f"Code implementation indicators: {code_score:.2f}",
        )

    def _validate_deployment_config(
        self,
        rule: QualityGateRule,
        deliverable: Dict[str, Any],
        context: Dict[str, Any],
    ) -> QualityValidation:
        """Validate deployment configuration."""
        content = deliverable.get("content", "").lower()

        deployment_elements = [
            "deployment",
            "docker",
            "kubernetes",
            "configuration",
            "environment",
            "container",
            "service",
            "port",
        ]

        deployment_score = sum(
            1 for element in deployment_elements if element in content
        ) / len(deployment_elements)

        return QualityValidation(
            rule_id=rule.rule_id,
            result=(
                ValidationResult.PASSED
                if deployment_score >= 0.3
                else ValidationResult.WARNING
            ),
            score=min(1.0, deployment_score * 2),
            message=f"Deployment configuration elements: {deployment_score:.2f}",
        )

    def validate_phase_completion(
        self,
        phase: str,
        deliverables: List[Dict[str, Any]],
        context: Optional[Dict[str, Any]] = None,
    ) -> PhaseQualityReport:
        """Validate complete phase against quality gates.

        Args:
            phase: Phase name (owner/architect/developer)
            deliverables: List of deliverables to validate
            context: Optional context for validation

        Returns:
            Complete phase quality report
        """
        context = context or {}
        phase_rules = self.get_phase_rules(phase)

        if not phase_rules:
            return PhaseQualityReport(
                phase=phase,
                overall_score=0.0,
                passed=False,
                summary=f"No quality rules defined for phase: {phase}",
                recommendations=["Define quality rules for this phase"],
            )

        all_validations = []
        total_weighted_score = 0.0
        total_weight = 0.0

        # Validate each deliverable against applicable rules
        for deliverable in deliverables:
            deliverable_type = deliverable.get("type", "")

            # Find applicable rules for this deliverable
            applicable_rules = self._get_applicable_rules(phase_rules, deliverable_type)

            for rule in applicable_rules:
                validation = self.validate_deliverable(rule, deliverable, context)
                all_validations.append(validation)

                # Calculate weighted score
                total_weighted_score += validation.score * rule.weight
                total_weight += rule.weight

        # Calculate overall score
        overall_score = total_weighted_score / total_weight if total_weight > 0 else 0.0

        # Determine if phase passed
        passing_threshold = 0.7  # 70% threshold
        passed = overall_score >= passing_threshold

        # Generate summary and recommendations
        failed_validations = [
            v for v in all_validations if v.result == ValidationResult.FAILED
        ]
        warning_validations = [
            v for v in all_validations if v.result == ValidationResult.WARNING
        ]

        summary = f"Phase {phase} quality score: {overall_score:.2f} ({'PASSED' if passed else 'FAILED'})"
        if failed_validations:
            summary += f" - {len(failed_validations)} failed validations"
        if warning_validations:
            summary += f" - {len(warning_validations)} warnings"

        recommendations = []
        if not passed:
            recommendations.append(
                f"Improve overall quality score above {passing_threshold:.0%}"
            )

        for validation in failed_validations:
            recommendations.append(f"Address failed validation: {validation.message}")

        for validation in warning_validations:
            if "recommendation" in validation.details:
                recommendations.append(validation.details["recommendation"])

        return PhaseQualityReport(
            phase=phase,
            overall_score=overall_score,
            passed=passed,
            validations=all_validations,
            summary=summary,
            recommendations=recommendations,
        )

    def _get_applicable_rules(
        self, phase_rules: List[QualityGateRule], deliverable_type: str
    ) -> List[QualityGateRule]:
        """Get rules applicable to a specific deliverable type.

        Args:
            phase_rules: All rules for the phase
            deliverable_type: Type of deliverable

        Returns:
            List of applicable rules
        """
        # For now, apply all rules to all deliverables
        # In future, could implement more sophisticated rule matching
        return [rule for rule in phase_rules if rule.enabled]

    def get_quality_summary(self, session_id: str) -> Dict[str, Any]:
        """Get quality summary for a session.

        Args:
            session_id: Session identifier

        Returns:
            Quality summary for the session
        """
        # This would integrate with SessionManager to get session data
        # For now, return a basic summary structure
        return {
            "session_id": session_id,
            "quality_level": self.quality_level.value,
            "phases_completed": [],
            "overall_quality_score": 0.0,
            "recommendations": [],
            "timestamp": datetime.now().isoformat(),
        }
