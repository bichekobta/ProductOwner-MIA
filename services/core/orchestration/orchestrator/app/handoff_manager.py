"""Agent Handoff Manager for IA-Factory.

Manages structured handoffs between agents with validation,
context transfer, and prerequisite checking following
functional specifications (FN-015, FN-025).
"""

from __future__ import annotations

import os
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from enum import Enum

from pydantic import BaseModel, Field

# Add project root to path for imports
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../../.."))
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


class AgentPhase(str, Enum):
    """Agent phases in the development workflow."""
    OWNER = "owner"
    ARCHITECT = "architect"
    DEVELOPER = "developer"


class HandoffStatus(str, Enum):
    """Handoff validation status."""
    PENDING = "pending"
    VALIDATED = "validated"
    REJECTED = "rejected"
    COMPLETED = "completed"


class DeliverableType(str, Enum):
    """Types of deliverables by phase."""
    # Owner deliverables
    REQUIREMENTS_DOC = "requirements_doc"
    USER_STORIES = "user_stories"
    ACCEPTANCE_CRITERIA = "acceptance_criteria"
    STAKEHOLDER_APPROVAL = "stakeholder_approval"

    # Architect deliverables
    TECHNICAL_SPEC = "technical_spec"
    ARCHITECTURE_DIAGRAM = "architecture_diagram"
    DATABASE_SCHEMA = "database_schema"
    API_DESIGN = "api_design"
    TECHNOLOGY_STACK = "technology_stack"

    # Developer deliverables
    WORKING_CODE = "working_code"
    UNIT_TESTS = "unit_tests"
    DOCUMENTATION = "documentation"
    DEPLOYMENT_CONFIG = "deployment_config"
    INTEGRATION_TESTS = "integration_tests"


class Deliverable(BaseModel):
    """Deliverable structure for handoffs."""
    type: DeliverableType
    content: Dict[str, Any]
    status: str = "completed"  # completed, pending, failed
    validation_notes: Optional[str] = None
    created_at: datetime = Field(default_factory=datetime.now)


class HandoffRequest(BaseModel):
    """Request to initiate an agent handoff."""
    session_id: str
    from_agent: AgentPhase
    to_agent: AgentPhase
    deliverables: List[Deliverable]
    completion_notes: Optional[str] = None


class HandoffValidation(BaseModel):
    """Handoff validation result."""
    is_valid: bool
    missing_deliverables: List[DeliverableType] = Field(default_factory=list)
    validation_errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    prerequisite_check: Dict[str, bool] = Field(default_factory=dict)


class HandoffResult(BaseModel):
    """Result of handoff execution."""
    handoff_id: str
    status: HandoffStatus
    from_agent: AgentPhase
    to_agent: AgentPhase
    validation: HandoffValidation
    context_transferred: Dict[str, Any]
    next_agent_context: Dict[str, Any]
    created_at: datetime = Field(default_factory=datetime.now)


class HandoffManager:
    """Manages structured handoffs between agents."""

    def __init__(self, session_manager):
        """Initialize handoff manager with session manager reference."""
        self.session_manager = session_manager
        self.phase_prerequisites = self._init_phase_prerequisites()
        self.required_deliverables = self._init_required_deliverables()

    def _init_phase_prerequisites(self) -> Dict[AgentPhase, List[str]]:
        """Initialize prerequisites for each phase."""
        return {
            AgentPhase.OWNER: [
                # Owner has no prerequisites - it's the starting phase
            ],
            AgentPhase.ARCHITECT: [
                "requirements_documented",
                "user_stories_defined",
                "stakeholder_approval_obtained"
            ],
            AgentPhase.DEVELOPER: [
                "technical_architecture_defined",
                "database_schema_designed",
                "api_contracts_specified",
                "technology_stack_selected"
            ]
        }

    def _init_required_deliverables(self) -> Dict[AgentPhase, List[DeliverableType]]:
        """Initialize required deliverables for each phase completion."""
        return {
            AgentPhase.OWNER: [
                DeliverableType.REQUIREMENTS_DOC,
                DeliverableType.USER_STORIES,
                DeliverableType.ACCEPTANCE_CRITERIA,
                DeliverableType.STAKEHOLDER_APPROVAL
            ],
            AgentPhase.ARCHITECT: [
                DeliverableType.TECHNICAL_SPEC,
                DeliverableType.ARCHITECTURE_DIAGRAM,
                DeliverableType.DATABASE_SCHEMA,
                DeliverableType.API_DESIGN,
                DeliverableType.TECHNOLOGY_STACK
            ],
            AgentPhase.DEVELOPER: [
                DeliverableType.WORKING_CODE,
                DeliverableType.UNIT_TESTS,
                DeliverableType.DOCUMENTATION,
                DeliverableType.DEPLOYMENT_CONFIG
            ]
        }

    def validate_handoff_prerequisites(
        self,
        from_phase: AgentPhase,
        to_phase: AgentPhase,
        session_context: Dict[str, Any]
    ) -> HandoffValidation:
        """Validate prerequisites for handoff between phases."""
        validation = HandoffValidation(is_valid=True)

        # Get required prerequisites for target phase
        prerequisites = self.phase_prerequisites.get(to_phase, [])

        # Check each prerequisite
        for prerequisite in prerequisites:
            is_met = self._check_prerequisite(prerequisite, session_context)
            validation.prerequisite_check[prerequisite] = is_met

            if not is_met:
                validation.is_valid = False
                validation.validation_errors.append(
                    f"Prerequisite not met: {prerequisite}"
                )

        return validation

    def validate_deliverables(
        self,
        phase: AgentPhase,
        provided_deliverables: List[Deliverable]
    ) -> HandoffValidation:
        """Validate that all required deliverables are provided."""
        validation = HandoffValidation(is_valid=True)

        required = set(self.required_deliverables.get(phase, []))
        provided = {d.type for d in provided_deliverables if d.status == "completed"}

        # Check for missing deliverables
        missing = required - provided
        if missing:
            validation.is_valid = False
            validation.missing_deliverables = list(missing)
            validation.validation_errors.extend([
                f"Missing required deliverable: {deliverable.value}"
                for deliverable in missing
            ])

        # Validate each provided deliverable
        for deliverable in provided_deliverables:
            if deliverable.status == "failed":
                validation.is_valid = False
                validation.validation_errors.append(
                    f"Failed deliverable: {deliverable.type.value}"
                )
            elif deliverable.status == "pending":
                validation.warnings.append(
                    f"Pending deliverable: {deliverable.type.value}"
                )

        return validation

    def _check_prerequisite(self, prerequisite: str, context: Dict[str, Any]) -> bool:
        """Check if a specific prerequisite is met in the session context."""
        prerequisite_checks = {
            "requirements_documented": self._check_requirements_documented,
            "user_stories_defined": self._check_user_stories_defined,
            "stakeholder_approval_obtained": self._check_stakeholder_approval,
            "technical_architecture_defined": self._check_technical_architecture,
            "database_schema_designed": self._check_database_schema,
            "api_contracts_specified": self._check_api_contracts,
            "technology_stack_selected": self._check_technology_stack
        }

        check_function = prerequisite_checks.get(prerequisite)
        if check_function:
            return check_function(context)

        # Default check: look for prerequisite in context
        return context.get(prerequisite, False)

    def _check_requirements_documented(self, context: Dict[str, Any]) -> bool:
        """Check if requirements are properly documented."""
        owner_deliverables = context.get("owner_deliverables", {})
        return (
            "requirements_doc" in owner_deliverables and
            owner_deliverables["requirements_doc"].get("status") == "completed"
        )

    def _check_user_stories_defined(self, context: Dict[str, Any]) -> bool:
        """Check if user stories are defined."""
        owner_deliverables = context.get("owner_deliverables", {})
        return (
            "user_stories" in owner_deliverables and
            owner_deliverables["user_stories"].get("status") == "completed"
        )

    def _check_stakeholder_approval(self, context: Dict[str, Any]) -> bool:
        """Check if stakeholder approval is obtained."""
        owner_deliverables = context.get("owner_deliverables", {})
        return (
            "stakeholder_approval" in owner_deliverables and
            owner_deliverables["stakeholder_approval"].get("status") == "completed"
        )

    def _check_technical_architecture(self, context: Dict[str, Any]) -> bool:
        """Check if technical architecture is defined."""
        architect_deliverables = context.get("architect_deliverables", {})
        return (
            "technical_spec" in architect_deliverables and
            architect_deliverables["technical_spec"].get("status") == "completed"
        )

    def _check_database_schema(self, context: Dict[str, Any]) -> bool:
        """Check if database schema is designed."""
        architect_deliverables = context.get("architect_deliverables", {})
        return (
            "database_schema" in architect_deliverables and
            architect_deliverables["database_schema"].get("status") == "completed"
        )

    def _check_api_contracts(self, context: Dict[str, Any]) -> bool:
        """Check if API contracts are specified."""
        architect_deliverables = context.get("architect_deliverables", {})
        return (
            "api_design" in architect_deliverables and
            architect_deliverables["api_design"].get("status") == "completed"
        )

    def _check_technology_stack(self, context: Dict[str, Any]) -> bool:
        """Check if technology stack is selected."""
        architect_deliverables = context.get("architect_deliverables", {})
        return (
            "technology_stack" in architect_deliverables and
            architect_deliverables["technology_stack"].get("status") == "completed"
        )

    async def execute_handoff(self, handoff_request: HandoffRequest) -> HandoffResult:
        """Execute structured handoff between agents."""
        try:
            # Generate handoff ID
            handoff_id = f"handoff-{handoff_request.session_id}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

            # Get current session context
            session_data = await self.session_manager.get_session(handoff_request.session_id)

            # 1. Validate prerequisites for target phase
            prerequisite_validation = self.validate_handoff_prerequisites(
                handoff_request.from_agent,
                handoff_request.to_agent,
                session_data.context
            )

            # 2. Validate deliverables from source phase
            deliverable_validation = self.validate_deliverables(
                handoff_request.from_agent,
                handoff_request.deliverables
            )

            # 3. Combine validations
            combined_validation = HandoffValidation(
                is_valid=(prerequisite_validation.is_valid and deliverable_validation.is_valid),
                missing_deliverables=deliverable_validation.missing_deliverables,
                validation_errors=(
                    prerequisite_validation.validation_errors +
                    deliverable_validation.validation_errors
                ),
                warnings=(
                    prerequisite_validation.warnings +
                    deliverable_validation.warnings
                ),
                prerequisite_check=prerequisite_validation.prerequisite_check
            )

            # 4. If validation passes, execute the handoff
            if combined_validation.is_valid:
                # Update session context with deliverables
                updated_context = await self._transfer_context(
                    handoff_request,
                    session_data.context
                )

                # Transition session to next phase
                await self.session_manager.transition_phase(
                    handoff_request.session_id,
                    handoff_request.from_agent.value,
                    handoff_request.to_agent.value,
                    self._format_deliverables_for_context(handoff_request.deliverables)
                )

                # Prepare context for next agent
                next_agent_context = self._prepare_next_agent_context(
                    handoff_request.to_agent,
                    updated_context
                )

                return HandoffResult(
                    handoff_id=handoff_id,
                    status=HandoffStatus.COMPLETED,
                    from_agent=handoff_request.from_agent,
                    to_agent=handoff_request.to_agent,
                    validation=combined_validation,
                    context_transferred=updated_context,
                    next_agent_context=next_agent_context
                )
            else:
                return HandoffResult(
                    handoff_id=handoff_id,
                    status=HandoffStatus.REJECTED,
                    from_agent=handoff_request.from_agent,
                    to_agent=handoff_request.to_agent,
                    validation=combined_validation,
                    context_transferred={},
                    next_agent_context={}
                )

        except Exception as e:
            # Create error result
            error_validation = HandoffValidation(
                is_valid=False,
                validation_errors=[f"Handoff execution error: {str(e)}"]
            )

            return HandoffResult(
                handoff_id=f"error-{datetime.now().strftime('%Y%m%d-%H%M%S')}",
                status=HandoffStatus.REJECTED,
                from_agent=handoff_request.from_agent,
                to_agent=handoff_request.to_agent,
                validation=error_validation,
                context_transferred={},
                next_agent_context={}
            )

    async def _transfer_context(
        self,
        handoff_request: HandoffRequest,
        current_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Transfer and merge context during handoff."""
        updated_context = current_context.copy()

        # Add handoff metadata
        handoff_key = f"{handoff_request.from_agent.value}_to_{handoff_request.to_agent.value}"
        updated_context[f"{handoff_key}_handoff"] = {
            "timestamp": datetime.now().isoformat(),
            "deliverables_count": len(handoff_request.deliverables),
            "completion_notes": handoff_request.completion_notes
        }

        # Add deliverables to context
        deliverables_key = f"{handoff_request.from_agent.value}_deliverables"
        updated_context[deliverables_key] = self._format_deliverables_for_context(
            handoff_request.deliverables
        )

        return updated_context

    def _format_deliverables_for_context(self, deliverables: List[Deliverable]) -> Dict[str, Any]:
        """Format deliverables for context storage."""
        return {
            deliverable.type.value: {
                "content": deliverable.content,
                "status": deliverable.status,
                "validation_notes": deliverable.validation_notes,
                "created_at": deliverable.created_at.isoformat()
            }
            for deliverable in deliverables
        }

    def _prepare_next_agent_context(
        self,
        next_agent: AgentPhase,
        session_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Prepare specific context for the next agent."""
        base_context = {
            "phase": next_agent.value,
            "session_id": session_context.get("session_id"),
            "project_name": session_context.get("project_name")
        }

        # Add phase-specific context
        if next_agent == AgentPhase.ARCHITECT:
            base_context.update({
                "requirements": session_context.get("owner_deliverables", {}),
                "focus_areas": ["technical_architecture", "system_design", "technology_selection"]
            })
        elif next_agent == AgentPhase.DEVELOPER:
            base_context.update({
                "requirements": session_context.get("owner_deliverables", {}),
                "architecture": session_context.get("architect_deliverables", {}),
                "focus_areas": ["implementation", "testing", "deployment"]
            })

        return base_context

    def get_phase_info(self, phase: AgentPhase) -> Dict[str, Any]:
        """Get information about a specific phase."""
        return {
            "phase": phase.value,
            "prerequisites": self.phase_prerequisites.get(phase, []),
            "required_deliverables": [
                deliverable.value for deliverable in
                self.required_deliverables.get(phase, [])
            ]
        }