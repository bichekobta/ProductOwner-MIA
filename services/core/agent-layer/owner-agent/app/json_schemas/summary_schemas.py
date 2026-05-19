"""JSON schemas for conversation summary structured outputs."""

SUMMARY_RISK_ITEM = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "name": {"type": "string"},
        "description": {"type": "string"},
        "impact": {"type": "string"},
        "likelihood": {"type": "string"},
        "mitigation": {"type": "string"},
    },
    "required": ["name"],
}

SUMMARY_TECH_TASK = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "type": {"type": "string"},
        "estimate_hours": {"type": "integer"},
    },
    "required": ["title", "description", "type", "estimate_hours"],
}

SUMMARY_USER_STORY = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "title": {"type": "string"},
        "description": {"type": "string"},
        "acceptance_criteria": {
            "type": "array",
            "items": {"type": "string"},
        },
        "priority": {"type": "string"},
        "estimate_story_points": {"type": "integer"},
        "technical_tasks": {
            "type": "array",
            "items": SUMMARY_TECH_TASK,
        },
    },
    "required": [
        "title",
        "description",
        "acceptance_criteria",
        "priority",
        "estimate_story_points",
        "technical_tasks",
    ],
}

SUMMARY_EPIC = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "name": {"type": "string"},
        "description": {"type": "string"},
        "business_value": {"type": "string"},
        "user_stories": {
            "type": "array",
            "items": SUMMARY_USER_STORY,
        },
    },
    "required": ["name", "description", "business_value", "user_stories"],
}

SUMMARY_RESPONSE_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "overview": {"type": "string"},
        "stakeholders": {"type": "array", "items": {"type": "string"}},
        "constraints": {"type": "array", "items": {"type": "string"}},
        "risks": {
            "type": "array",
            "items": SUMMARY_RISK_ITEM,
        },
        "epics": {
            "type": "array",
            "items": SUMMARY_EPIC,
        },
        "open_questions": {"type": "array", "items": {"type": "string"}},
    },
    "required": [
        "overview",
        "stakeholders",
        "constraints",
        "risks",
        "epics",
        "open_questions",
    ],
}

