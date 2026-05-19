"""Graph builder for developer agent.

Assembles the complete LangGraph workflow.
"""

from __future__ import annotations

import logging
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from app.services.graph.graph_state import AgentState
from app.services.graph.nodes.node_retriever import retriever
from app.services.graph.nodes.node_composer import composer
from app.services.graph.nodes.node_coder import coder
from app.services.graph.nodes.node_validator import validator
from app.services.graph.nodes.node_finalizer import finalizer
from app.services.graph.graph_routers import route_after_coder, route_after_validator

logger = logging.getLogger(__name__)

def build_graph() -> StateGraph:
    """
    Build LangGraph workflow with ITERATIVE execution.

    Flow (Fase 7 - ITERATIVE):
        START → retriever → composer → coder (item 1) → [router]
                                         ↑                   ↓
                                         └─────(loop)────────┘
                                                             ↓ (all items done)
                                                        validator → finalizer → END

    ITERATIVE FLOW:
    1. composer generates plan with N items
    2. coder executes item 1
    3. router checks: more items? → loop to coder (item 2)
    4. repeat until all items completed
    5. router: all done? → validator
    6. finalizer pushes code and cleans up

    Changes from Fase 6:
    - ADDED route_after_coder: Conditional routing between coder and validator [Fase 7]
    - MODIFIED coder: Now executes ONE item at a time instead of entire plan [Fase 7]
    - MODIFIED composer: Now generates structured list of executable items [Fase 7]

    Previous changes:
    - Removed spec_builder (replaced by composer) [Fase 2]
    - Removed planner (stub without value) [Fase 3]
    - Removed tester (stub placeholder) [Fase 3]
    - Renamed vcs → finalizer for clarity [Fase 4]
    - ADDED composer: Transforms context → comprehensive plan [Fase 5]
    - ADDED validator: Verifies completeness of generated code [Fase 6]

    Nodes:
    - retriever: RAG context gathering (Qdrant + Jira + Confluence + MinIO)
    - composer: Context → structured plan with executable items
    - coder: ITERATIVE code generation (one item at a time)
    - validator: Validates all planned files exist
    - finalizer: VCS push, workspace snapshot, MinIO upload, cleanup
    """
    builder = StateGraph(AgentState)

    builder.add_node("retriever", retriever)
    builder.add_node("composer", composer)
    builder.add_node("coder", coder)  # Now executes ONE item per invocation
    builder.add_node("validator", validator)
    builder.add_node("finalizer", finalizer)

    builder.add_edge(START, "retriever")
    builder.add_edge("retriever", "composer")
    builder.add_edge("composer", "coder")  # Start with first item

    builder.add_conditional_edges(
        "coder",  # Source node
        route_after_coder,  # Routing function
        {
            "coder": "coder",        # Loop back for next item
            "validator": "validator"  # All items done, validate
        }
    )

    builder.add_conditional_edges(
        "validator",
        route_after_validator,
        {
            "coder": "coder",
            "finalizer": "finalizer",
        },
    )
    builder.add_edge("finalizer", END)

    memory = InMemorySaver()
    
    return builder.compile(checkpointer=memory)
