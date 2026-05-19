"""Document processing utilities for intelligent extraction."""

import json
import logging
import re
from collections import defaultdict
from typing import Any, Dict, List

logger = logging.getLogger(__name__)


def create_smart_chunks(
    text: str, chunk_size: int = 5000, overlap: int = 500
) -> List[Dict[str, Any]]:
    """
    Create smart chunks from text respecting markdown structure.

    This function divides long documents into manageable chunks while:
    - Respecting markdown section boundaries (##, ###, etc.)
    - Keeping paragraphs intact
    - Providing overlap for context continuity
    - Including metadata for each chunk

    Args:
        text: The text to chunk
        chunk_size: Maximum size of each chunk in characters (default: 5000)
        overlap: Number of characters to overlap between chunks (default: 500)

    Returns:
        List of chunks with metadata:
        [
            {
                "text": "chunk content",
                "chunk_index": 0,
                "total_chunks": 4,
                "section_title": "## Section Name",
                "char_count": 4850,
                "has_next": True
            },
            ...
        ]

    Example:
        >>> text = "# Title\\n\\n## Section 1\\nContent..."
        >>> chunks = create_smart_chunks(text, chunk_size=1000)
        >>> len(chunks)
        3
    """
    if not text or not text.strip():
        return []

    # Si el texto es más pequeño que chunk_size, retornar como un solo chunk
    if len(text) <= chunk_size:
        return [
            {
                "text": text,
                "chunk_index": 0,
                "total_chunks": 1,
                "section_title": _extract_first_title(text),
                "char_count": len(text),
                "has_next": False,
            }
        ]

    chunks = []
    current_pos = 0
    text_length = len(text)

    # Split text into sections based on markdown headers
    sections = _split_into_sections(text)

    current_chunk = ""
    current_section_title = ""

    for section in sections:
        section_text = section["text"]
        section_title = section["title"]

        # Si agregar esta sección excede el chunk_size
        if len(current_chunk) + len(section_text) > chunk_size:
            # Si el chunk actual no está vacío, guardarlo
            if current_chunk:
                chunks.append(
                    {
                        "text": current_chunk.strip(),
                        "chunk_index": len(chunks),
                        "total_chunks": -1,  # Se actualizará al final
                        "section_title": current_section_title,
                        "char_count": len(current_chunk.strip()),
                        "has_next": True,
                    }
                )

                # Preparar nuevo chunk con overlap
                if overlap > 0:
                    # Tomar las últimas `overlap` caracteres del chunk anterior
                    overlap_text = current_chunk.strip()[-overlap:]
                    current_chunk = overlap_text + "\n\n"
                else:
                    current_chunk = ""

            # Si la sección por sí sola es más grande que chunk_size
            if len(section_text) > chunk_size:
                # Dividir la sección en párrafos
                paragraphs = _split_into_paragraphs(section_text)

                for para in paragraphs:
                    # Si el párrafo solo es muy grande, dividirlo por caracteres
                    if len(para) > chunk_size:
                        # Dividir en chunks más pequeños
                        for i in range(0, len(para), chunk_size - overlap):
                            segment = para[i : i + chunk_size]
                            if len(current_chunk) + len(segment) > chunk_size:
                                if current_chunk:
                                    chunks.append(
                                        {
                                            "text": current_chunk.strip(),
                                            "chunk_index": len(chunks),
                                            "total_chunks": -1,
                                            "section_title": section_title,
                                            "char_count": len(current_chunk.strip()),
                                            "has_next": True,
                                        }
                                    )
                                    if overlap > 0:
                                        current_chunk = (
                                            current_chunk.strip()[-overlap:] + "\n\n"
                                        )
                                    else:
                                        current_chunk = ""

                            current_chunk += segment + " "
                            current_section_title = section_title
                    elif len(current_chunk) + len(para) > chunk_size:
                        if current_chunk:
                            chunks.append(
                                {
                                    "text": current_chunk.strip(),
                                    "chunk_index": len(chunks),
                                    "total_chunks": -1,
                                    "section_title": section_title,
                                    "char_count": len(current_chunk.strip()),
                                    "has_next": True,
                                }
                            )

                            # Overlap
                            if overlap > 0:
                                current_chunk = (
                                    current_chunk.strip()[-overlap:] + "\n\n"
                                )
                            else:
                                current_chunk = ""

                        current_chunk += para + "\n\n"
                        current_section_title = section_title
                    else:
                        current_chunk += para + "\n\n"
                        current_section_title = section_title
            else:
                current_chunk += section_text
                current_section_title = section_title
        else:
            current_chunk += section_text
            if not current_section_title:
                current_section_title = section_title

    # Agregar el último chunk si existe
    if current_chunk.strip():
        chunks.append(
            {
                "text": current_chunk.strip(),
                "chunk_index": len(chunks),
                "total_chunks": -1,
                "section_title": current_section_title,
                "char_count": len(current_chunk.strip()),
                "has_next": False,
            }
        )

    # Actualizar total_chunks y has_next
    total = len(chunks)
    for i, chunk in enumerate(chunks):
        chunk["total_chunks"] = total
        chunk["has_next"] = i < total - 1

    return chunks


def _split_into_sections(text: str) -> List[Dict[str, str]]:
    """
    Split text into sections based on markdown headers.

    Returns:
        List of sections with title and text
    """
    # Regex para detectar headers markdown (##, ###, etc.)
    header_pattern = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)

    sections = []
    matches = list(header_pattern.finditer(text))

    if not matches:
        # No hay headers, retornar todo el texto como una sección
        return [{"title": "", "text": text}]

    # Procesar cada sección
    for i, match in enumerate(matches):
        title = match.group(0)  # Header completo (e.g., "## Section")
        start = match.start()

        # Determinar el final de esta sección
        if i < len(matches) - 1:
            end = matches[i + 1].start()
        else:
            end = len(text)

        section_text = text[start:end].strip()

        sections.append({"title": title, "text": section_text + "\n\n"})

    return sections


def _split_into_paragraphs(text: str) -> List[str]:
    """
    Split text into paragraphs.

    Args:
        text: Text to split

    Returns:
        List of paragraphs
    """
    # Dividir por doble salto de línea (párrafos)
    paragraphs = re.split(r"\n\s*\n", text)

    # Limpiar y filtrar vacíos
    paragraphs = [p.strip() for p in paragraphs if p.strip()]

    return paragraphs


def _extract_first_title(text: str) -> str:
    """
    Extract the first markdown title from text.

    Args:
        text: Text to extract title from

    Returns:
        First title found or empty string
    """
    header_pattern = re.compile(r"^(#{1,6})\s+(.+)$", re.MULTILINE)
    match = header_pattern.search(text)

    if match:
        return match.group(0)

    return ""


async def extract_categorized_information(
    text_content: str, filename: str, llm_client
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Extract and categorize information from document using LLM.

    This function:
    1. Chunks the document intelligently
    2. For each chunk, uses LLM to extract categorized information
    3. Parses and consolidates the JSON responses
    4. Returns structured data by category

    Args:
        text_content: Full document text to analyze
        filename: Name of the document (for metadata)
        llm_client: LLM client instance for making API calls

    Returns:
        Dictionary with category as key and list of extracted items:
        {
            "functional_requirements": [
                {"text": "User login", "chunk_index": 0, "filename": "spec.txt"},
                {"text": "Product catalog", "chunk_index": 0, "filename": "spec.txt"}
            ],
            "technical_stack": [
                {"text": "React 18", "chunk_index": 1, "filename": "spec.txt"}
            ],
            ...
        }

    Example:
        >>> llm_client = LLMClient()
        >>> result = await extract_categorized_information(
        ...     text_content="# Project\\n\\n## Tech Stack\\nReact, Node.js",
        ...     filename="spec.txt",
        ...     llm_client=llm_client
        ... )
        >>> result["technical_stack"]
        [{"text": "React", "chunk_index": 0, ...}, ...]
    """
    from .extraction_config import get_extraction_prompt

    logger.info(f"🔍 Starting extraction for document: {filename}")

    # Step 1: Chunk the document
    chunks = create_smart_chunks(text_content, chunk_size=5000, overlap=500)
    logger.info(f"📄 Document split into {len(chunks)} chunks")

    # Step 2: Extract from each chunk
    extracted_data = defaultdict(list)

    for chunk_info in chunks:
        chunk_text = chunk_info["text"]
        chunk_index = chunk_info["chunk_index"]
        total_chunks = chunk_info["total_chunks"]

        try:
            logger.info(
                f"🔄 Processing chunk {chunk_index + 1}/{total_chunks} "
                f"({chunk_info['char_count']} chars)"
            )

            # Generate extraction prompt
            prompt = get_extraction_prompt(chunk_text, chunk_index, total_chunks)

            # Call LLM
            response = await llm_client.chat_completion(
                messages=[{"role": "user", "content": prompt}],
                model="gpt-4o-mini",
                temperature=0.1,  # Low temperature for consistent extraction
                max_tokens=2000,  # Allow longer responses for extraction
            )

            # Parse response
            response_text = response["choices"][0]["message"]["content"]

            # Debug: Log full response for first chunk
            if chunk_index == 0:
                logger.info(
                    f"📝 First chunk response (first 1000 chars): {response_text[:1000]}"
                )

            # Try to extract JSON even if there's extra text
            extracted_json = _extract_json_from_response(response_text)

            if not extracted_json:
                logger.warning(
                    f"⚠️ No valid JSON in LLM response for chunk {chunk_index}"
                )
                logger.info(f"Full response was:\n{response_text}\n")
                continue

            # Add to extracted data
            for category, items in extracted_json.items():
                if items and isinstance(items, list):
                    for item in items:
                        if isinstance(item, str) and item.strip():
                            extracted_data[category].append(
                                {
                                    "text": item.strip(),
                                    "chunk_index": chunk_index,
                                    "filename": filename,
                                    "section_title": chunk_info.get(
                                        "section_title", ""
                                    ),
                                }
                            )

            logger.info(
                f"✅ Extracted {sum(len(items) for items in extracted_json.values())} "
                f"items from chunk {chunk_index + 1}"
            )

        except Exception as e:
            logger.error(
                f"❌ Error processing chunk {chunk_index}: {str(e)}", exc_info=True
            )
            # Continue with next chunk even if this one fails
            continue

    # Step 3: Return consolidated results
    result = dict(extracted_data)
    total_items = sum(len(items) for items in result.values())

    logger.info(
        f"✅ Extraction complete for {filename}: "
        f"{total_items} items across {len(result)} categories"
    )

    return result


def _extract_json_from_response(text: str) -> Dict[str, List[str]]:
    """
    Extract JSON object from LLM response text.

    Handles cases where LLM includes extra text around JSON.

    Args:
        text: Response text from LLM

    Returns:
        Parsed JSON dict or empty dict if parsing fails
    """
    try:
        # First, try direct parsing
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Try to find JSON object in text
    # Look for { ... } pattern
    start_idx = text.find("{")
    end_idx = text.rfind("}")

    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        json_str = text[start_idx : end_idx + 1]
        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            pass

    # Try to find JSON in code blocks
    code_block_pattern = r"```(?:json)?\s*(\{.*?\})\s*```"
    matches = re.findall(code_block_pattern, text, re.DOTALL)

    for match in matches:
        try:
            return json.loads(match)
        except json.JSONDecodeError:
            continue

    logger.warning("⚠️ Could not extract valid JSON from LLM response")
    return {}
