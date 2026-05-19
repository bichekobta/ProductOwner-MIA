"""Graph routing logic for developer agent.

Determines the next node based on current state.
"""

from __future__ import annotations

import logging
from typing import Any, Dict

from app.services.graph.graph_state import AgentState
from app.services.graph.graph_utils import _emit

logger = logging.getLogger(__name__)

def route_after_coder(state: AgentState) -> str:
    """
    Conditional routing function: decides whether to continue coding or validate.

    Returns:
        - "coder": Continue with next item (more items remaining)
        - "validator": All items completed, proceed to validation
    """
    plan_items = state.get("plan_items", [])
    current_item_index = state.get("current_item_index", 0)

    if state.get("abort_coding"):
        logger.error(
            "[Router] Abort requested by coder | thread=%s | item_index=%s",
            state.get("thread_id"),
            current_item_index,
        )
        _emit(
            "developer.router_abort",
            {
                "thread_id": state.get("thread_id"),
                "session_id": state.get("session_id"),
                "current_index": current_item_index,
                "next_node": "validator",
            },
        )
        return "validator"

    if state.get("needs_retry"):
        logger.warning(
            "[Router] Retry requested by coder | thread=%s | item_index=%s",
            state.get("thread_id"),
            current_item_index,
        )
        _emit(
            "developer.router_retry",
            {
                "thread_id": state.get("thread_id"),
                "session_id": state.get("session_id"),
                "current_index": current_item_index,
                "next_node": "coder",
            },
        )
        return "coder"

    if not plan_items:
        logger.warning(
            "[Router]   plan_items is empty | thread=%s | Forcing route to validator",
            state.get("thread_id"),
        )
        _emit(
            "developer.router_fallback",
            {
                "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                "reason": "plan_items empty, routing to validator",
                "next_node": "validator",
            },
        )
        return "validator"

    has_more_items = current_item_index < len(plan_items)

    if has_more_items:
        remaining = len(plan_items) - current_item_index
        logger.info(
            "[Router]  More items remaining | current_index=%s | total=%s | remaining=%s | next=coder",
            current_item_index,
            len(plan_items),
            remaining,
        )
        _emit(
            "developer.router_continue",
            {
                "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                "current_index": current_item_index,
                "total_items": len(plan_items),
                "remaining": remaining,
                "next_node": "coder",
            },
        )
        return "coder"  # Continue to next item
    else:
        logger.info(
            "[Router]  All items completed | total=%s | completed=%s | next=validator",
            len(plan_items),
            len(state.get("completed_items", [])),
        )
        _emit(
            "developer.router_complete",
            {
                "thread_id": state.get("thread_id"),
            "session_id": state.get("session_id"),
                "total_items": len(plan_items),
                "completed_items": len(state.get("completed_items", [])),
                "next_node": "validator",
            },
        )
        return "validator"  # All items done, validate



def route_after_validator(state: AgentState) -> str:
    """
    Conditional routing after validator.

    Returns:
        - "coder": Attempt a single recovery item if needed
        - "finalizer": Proceed to finalize when validation is done
    """
    if state.get("needs_recovery"):
        logger.warning(
            "[ValidatorRouter] Routing to coder for recovery | thread=%s",
            state.get("thread_id"),
        )
        _emit(
            "developer.validator_recovery",
            {
                "thread_id": state.get("thread_id"),
                "session_id": state.get("session_id"),
                "next_node": "coder",
            },
        )
        return "coder"
    return "finalizer"
