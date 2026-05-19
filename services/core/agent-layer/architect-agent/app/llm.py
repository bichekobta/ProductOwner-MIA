"""LLM Gateway client for the architect agent."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Sequence

import httpx

from .config import settings
from .db import log_token_usage


logger = logging.getLogger(__name__)


SYSTEM_PROMPT = (
    "You are the IA-Factory architecture agent. Collaborate with the human architect to "
    "shape robust software architectures. Always produce rigorous technical artefacts "
    "with clear rationale, C4/sequence diagrams (use Mermaid), component responsibilities, "
    "quality attribute considerations, and implementation guidance."
)


class ArchitectureLLM:
    """LLM client that uses LLM Gateway instead of direct OpenAI calls."""

    def __init__(self) -> None:
        # Use LLM Gateway URL from environment or default
        gateway_url = settings.llm_gateway_url if hasattr(settings, 'llm_gateway_url') else "http://llm-gateway:8080"
        self.gateway_url = gateway_url.rstrip("/")
        self.embeddings_url = settings.embeddings_service_url if hasattr(settings, 'embeddings_service_url') else "http://embeddings-service:8210"
        logger.info(f"Architect LLM using Gateway: {self.gateway_url}")
        logger.info(f"Architect LLM using Embeddings: {self.embeddings_url}")

    def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding for a single text using embeddings service.
        
        Args:
            text: Text to embed
            
        Returns:
            List of floats representing the embedding vector
        """
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.post(
                    f"{self.embeddings_url}/v1/embeddings",
                    json={"input": text}  # Changed from "text" to "input"
                )
                response.raise_for_status()
                data = response.json()
                return data.get("embedding", [])
        except Exception as exc:
            logger.error(f"Embedding generation failed: {exc}")
            raise RuntimeError(f"Failed to generate embedding: {exc}") from exc

    def embed_texts(self, texts: Sequence[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts using embeddings service.
        
        Args:
            texts: Sequence of texts to embed
            
        Returns:
            List of embedding vectors
        """
        try:
            with httpx.Client(timeout=60.0) as client:
                response = client.post(
                    f"{self.embeddings_url}/v1/embeddings/batch",
                    json={"inputs": list(texts)}  # Changed from "texts" to "inputs"
                )
                response.raise_for_status()
                data = response.json()
                return data.get("embeddings", [])
        except Exception as exc:
            logger.error(f"Batch embedding generation failed: {exc}")
            raise RuntimeError(f"Failed to generate embeddings: {exc}") from exc

    def generate_document(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate architecture document using LLM Gateway.
        
        Args:
            payload: Dictionary with:
                - messages: List of chat messages
                - model: Optional model name
                - temperature: Optional temperature
                - max_tokens: Optional max tokens
                - fallback_title: Fallback title if generation fails
                
        Returns:
            Dictionary with:
                - payload: Parsed JSON response from LLM
                - model: Model used
                - usage: Token usage stats
        """
        messages = payload["messages"]
        chat_settings = settings.chat
        
        # Prepare LLM Gateway request
        llm_request = {
            "messages": messages,
            "temperature": payload.get("temperature", chat_settings.temperature),
            "max_tokens": payload.get("max_tokens", chat_settings.max_tokens),
        }
        
        # Add model from payload (from Orchestrator config) or use settings default
        if payload.get("model"):
            llm_request["model"] = payload["model"]
        else:
            llm_request["model"] = chat_settings.model
        
        # Add instruction for JSON response in the last user message
        # Modify last message to request JSON format
        if messages and messages[-1].get("role") == "user":
            messages[-1]["content"] += (
                "\n\nIMPORTANT: You must respond ONLY with valid JSON. "
                "No markdown, no code blocks, just raw JSON."
            )
        
        try:
            logger.info(f"Calling LLM Gateway for document generation (model: {llm_request.get('model', chat_settings.model)})")
            
            start_time = time.time()
            with httpx.Client(timeout=120.0) as client:
                response = client.post(
                    f"{self.gateway_url}/api/v1/chat/completions",
                    json=llm_request
                )
                response.raise_for_status()
                llm_response = response.json()
            
            response_time_ms = int((time.time() - start_time) * 1000)
            
            # Extract content from LLM Gateway response
            # Gateway returns OpenAI-compatible format
            choices = llm_response.get("choices", [])
            if not choices:
                raise RuntimeError("LLM Gateway returned no choices")
            
            content = choices[0].get("message", {}).get("content", "{}")
            model_used = llm_response.get("model", llm_request.get("model", chat_settings.model))
            usage = llm_response.get("usage", {})
            
            # Log token usage
            try:
                log_token_usage(
                    model_name=model_used,
                    provider=llm_response.get("provider", "unknown"),
                    prompt_tokens=usage.get("prompt_tokens", 0),
                    completion_tokens=usage.get("completion_tokens", 0),
                    response_time_ms=response_time_ms,
                    project_id=payload.get("project_id"),
                    workspace_id=payload.get("workspace_id"),
                    temperature=llm_request.get("temperature"),
                    max_tokens_requested=llm_request.get("max_tokens")
                )
            except Exception as e:
                logger.warning(f"Failed to log token usage: {e}")
            
            # Parse JSON response
            try:
                # Clean content if it has markdown code blocks
                content_clean = content.strip()
                if content_clean.startswith("```"):
                    # Extract JSON from markdown code block
                    lines = content_clean.split("\n")
                    if len(lines) > 2:
                        content_clean = "\n".join(lines[1:-1])
                    content_clean = content_clean.strip()

                # Extract JSON object if extra text is present
                if not content_clean.startswith("{") or not content_clean.endswith("}"):
                    start_idx = content_clean.find("{")
                    end_idx = content_clean.rfind("}")
                    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                        content_clean = content_clean[start_idx : end_idx + 1].strip()

                parsed = json.loads(content_clean)
            except json.JSONDecodeError as exc:
                logger.error(f"LLM returned non-JSON response: {content[:200]}")
                raise RuntimeError("LLM returned non-JSON response") from exc
            
            # Ensure required fields exist
            parsed.setdefault("document_markdown", "")
            parsed.setdefault("summary", "")
            parsed.setdefault("highlights", [])
            parsed.setdefault("pending_questions", [])
            parsed.setdefault("decisions", [])
            parsed.setdefault("title", payload.get("fallback_title", "Architecture Overview"))
            parsed.setdefault("next_steps", [])
            
            logger.info(f"Document generated successfully using model: {model_used}")
            
            return {
                "payload": parsed,
                "model": model_used,
                "usage": usage,
            }
            
        except httpx.HTTPError as exc:
            logger.error(f"LLM Gateway request failed: {exc}")
            raise RuntimeError(f"LLM Gateway request failed: {exc}") from exc


llm = ArchitectureLLM()
