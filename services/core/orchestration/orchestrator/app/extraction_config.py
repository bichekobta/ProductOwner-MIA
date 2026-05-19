"""Configuration for intelligent document extraction."""

from typing import Dict, List

# Categorías de extracción con descripciones
EXTRACTION_CATEGORIES: Dict[str, str] = {
    "functional_requirements": (
        "User features, capabilities, use cases, functional specifications, "
        "system behaviors, user interactions"
    ),
    "technical_stack": (
        "Technologies, frameworks, programming languages, databases, "
        "infrastructure components, tools, libraries"
    ),
    "non_functional_requirements": (
        "Performance requirements, security requirements, scalability, "
        "reliability, availability, maintainability"
    ),
    "business_goals": (
        "Business objectives, success metrics, ROI, KPIs, strategic goals, "
        "value propositions"
    ),
    "architecture_patterns": (
        "Design patterns, architectural decisions, system design, "
        "component structure, integration patterns"
    ),
    "implementation_details": (
        "Code examples, configurations, setup steps, deployment instructions, "
        "technical implementation guidance"
    ),
    "user_stories": (
        "User workflows, personas, user journeys, scenarios, "
        "user requirements, acceptance criteria"
    ),
}

# Mapeo de categoría a agentes relevantes
CATEGORY_TO_AGENT_MAPPING: Dict[str, List[str]] = {
    # Functional info: Owner needs for requirements, Architect needs for context
    "functional_requirements": ["owner", "architect"],
    "business_goals": ["owner", "architect"],
    "user_stories": ["owner"],
    "stakeholders": ["owner"],
    "project_scope": ["owner", "architect"],
    "success_metrics": ["owner"],
    # Technical info: Architect for design, Developer for implementation
    "technical_stack": ["architect", "developer"],
    "architecture_patterns": ["architect"],
    "non_functional_requirements": ["architect"],
    "infrastructure": ["architect"],
    "integrations": ["architect"],
    "security_requirements": ["architect"],
    "performance_requirements": ["architect"],
    # Implementation info: Developer focused
    "implementation_details": ["developer"],
    "code_examples": ["developer"],
    "api_specifications": [
        "developer",
        "architect",
    ],  # Architect may need API design context
    "data_models": [
        "developer",
        "architect",
    ],  # Architect may need data architecture context
    "testing_requirements": ["developer"],
}


def get_agent_relevance(category: str) -> List[str]:
    """
    Get list of relevant agent types for a given category.

    Args:
        category: The category name (e.g., "technical_stack")

    Returns:
        List of agent types (e.g., ["architect", "developer"])
        Defaults to all agents if category not found
    """
    return CATEGORY_TO_AGENT_MAPPING.get(category, ["owner", "architect", "developer"])


def get_extraction_prompt(chunk_text: str, chunk_index: int, total_chunks: int) -> str:
    """
    Generate the prompt for LLM extraction.

    Args:
        chunk_text: The text chunk to analyze
        chunk_index: Index of current chunk
        total_chunks: Total number of chunks

    Returns:
        Formatted prompt for LLM
    """
    categories_list = "\n".join(
        [f"- {cat}: {desc}" for cat, desc in EXTRACTION_CATEGORIES.items()]
    )

    prompt = f"""Analyze the following technical document text (chunk {chunk_index + 1}/{total_chunks}) and extract information into specific categories.

CATEGORIES TO EXTRACT:
{categories_list}

DOCUMENT TEXT:
```
{chunk_text}
```

INSTRUCTIONS:
1. Read the text carefully and identify relevant information for each category
2. Extract concise bullet points (not full sentences unless necessary)
3. Only include categories where you find relevant information
4. If no information is found for a category, omit it from the response
5. Be specific and technical when extracting information
6. Preserve technical terms, version numbers, and specific details

OUTPUT FORMAT:
Return a JSON object with category names as keys and arrays of extracted information as values.

Example:
{{
    "technical_stack": [
        "React 18 with Next.js 14 for frontend",
        "Node.js + Express for backend REST API",
        "PostgreSQL 15 for transactional data"
    ],
    "functional_requirements": [
        "Product catalog with multiple categories",
        "Advanced search with filters",
        "Shopping cart functionality"
    ]
}}

IMPORTANT:
- Return ONLY valid JSON
- Do not include explanatory text outside the JSON
- Use double quotes for strings
- Ensure all brackets and braces are properly closed

JSON OUTPUT:"""

    return prompt


def get_category_description(category: str) -> str:
    """
    Get description for a category.

    Args:
        category: Category name

    Returns:
        Description string or empty if not found
    """
    return EXTRACTION_CATEGORIES.get(category, "")


def get_all_categories() -> List[str]:
    """
    Get list of all extraction categories.

    Returns:
        List of category names
    """
    return list(EXTRACTION_CATEGORIES.keys())
