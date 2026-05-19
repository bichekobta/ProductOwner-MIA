"""Runner that executes the architect LangGraph."""

from __future__ import annotations

import uuid
from typing import Any, Dict

from .graph import build_graph
from .models import AgentExecutionRequest, AgentExecutionResponse


graph = build_graph()


def run_request(request: AgentExecutionRequest) -> AgentExecutionResponse:
    thread_id = request.session_id or f"architect-{uuid.uuid4()}"
    result = graph.invoke(
        {"request": request, "logs": {}}, config={"thread_id": thread_id}
    )
    response = result.get("response")
    if not isinstance(response, AgentExecutionResponse):
        raise RuntimeError("Architect agent returned an invalid response payload")
    return response

